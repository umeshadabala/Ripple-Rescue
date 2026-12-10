"""Cloud Firestore persistence repository with atomic transactions and pagination."""

import logging
from typing import Any, List, Optional, Tuple

from backend.app.db.database import PersistedSnapshot
from backend.app.gcp.cloud_logging import log_structured
from backend.app.models.domain import (
    AffectedCommunity,
    AuditLogEntry,
    DeliveryProposal,
    DemandWeights,
    EmergencyIncident,
    HazardZone,
    OrchestrationRunTrace,
    Vehicle,
    Warehouse,
)

logger = logging.getLogger("ripple_rescue.firestore")


class FirestoreRepository:
    """Persistent Cloud Firestore repository implementing atomic stock/fleet transactions."""

    def __init__(
        self,
        project_id: str,
        database_id: str = "(default)",
        client: Any = None,
    ) -> None:
        self.project_id = project_id
        self.database_id = database_id
        if client is not None:
            self._client = client
        else:
            import google.cloud.firestore as firestore

            self._client = firestore.Client(
                project=project_id or None,
                database=database_id,
            )

    @property
    def backend_label(self) -> str:
        return "firestore-persistent"

    def _col(self, name: str) -> Any:
        return self._client.collection(name)

    def load_snapshot(self) -> Optional[PersistedSnapshot]:
        """Load persisted operational snapshot from Firestore collections."""
        try:
            meta_doc = self._col("app_settings").document("scenario_state").get()
            if not meta_doc.exists:
                return None
            meta = meta_doc.to_dict() or {}

            emergency_incidents = [
                EmergencyIncident.model_validate(d.to_dict())
                for d in self._col("incidents").stream()
            ]
            communities = [
                AffectedCommunity.model_validate(d.to_dict())
                for d in self._col("affected_communities").stream()
            ]
            warehouses = [
                Warehouse.model_validate(d.to_dict()) for d in self._col("warehouses").stream()
            ]
            vehicles = [Vehicle.model_validate(d.to_dict()) for d in self._col("vehicles").stream()]
            hazards = [
                HazardZone.model_validate(d.to_dict()) for d in self._col("hazards").stream()
            ]
            deliveries = [
                DeliveryProposal.model_validate(d.to_dict())
                for d in self._col("deliveries").stream()
            ]
            run_history = [
                OrchestrationRunTrace.model_validate(d.to_dict())
                for d in self._col("agent_runs").stream()
            ]
            audit_log = [
                AuditLogEntry.model_validate(d.to_dict()) for d in self._col("audit_logs").stream()
            ]
            run_history.sort(key=lambda r: r.started_at)
            audit_log.sort(key=lambda a: a.timestamp)

            return PersistedSnapshot(
                active_scenario_id=str(meta.get("active_scenario_id", "vijayawada-flood")),
                simulation_tick=int(meta.get("simulation_tick", 0)),
                last_run_at=str(meta.get("last_run_at", "")),
                pipeline_duration_ms=float(meta.get("pipeline_duration_ms", 0.0)),
                weights=DemandWeights.model_validate(meta.get("weights") or {}),
                emergency_incidents=emergency_incidents,
                communities=communities,
                warehouses=warehouses,
                vehicles=vehicles,
                hazards=hazards,
                deliveries=deliveries,
                run_history=run_history,
                audit_log=audit_log,
            )
        except Exception as exc:
            log_structured(
                logger,
                logging.ERROR,
                "Firestore load_snapshot failed",
                error=type(exc).__name__,
            )
            raise

    def save_snapshot(self, snapshot: PersistedSnapshot) -> None:
        """Persist current operational snapshot via Firestore batched writes."""
        batch = self._client.batch()

        state_ref = self._col("app_settings").document("scenario_state")
        batch.set(
            state_ref,
            {
                "active_scenario_id": snapshot.active_scenario_id,
                "simulation_tick": snapshot.simulation_tick,
                "last_run_at": snapshot.last_run_at,
                "pipeline_duration_ms": snapshot.pipeline_duration_ms,
                "weights": snapshot.weights.model_dump(),
            },
        )

        collections_items: List[Tuple[str, str, Any]] = []
        for inc in snapshot.emergency_incidents:
            collections_items.append(("incidents", inc.id, inc.model_dump()))
        for comm in snapshot.communities:
            collections_items.append(("affected_communities", comm.id, comm.model_dump()))
        for wh in snapshot.warehouses:
            collections_items.append(("warehouses", wh.id, wh.model_dump()))
        for veh in snapshot.vehicles:
            collections_items.append(("vehicles", veh.id, veh.model_dump()))
        for hz in snapshot.hazards:
            collections_items.append(("hazards", hz.id, hz.model_dump()))
        for dlv in snapshot.deliveries:
            collections_items.append(("deliveries", dlv.id, dlv.model_dump()))
        for run in snapshot.run_history[-25:]:
            collections_items.append(("agent_runs", run.run_id, run.model_dump()))
        for aud in snapshot.audit_log[-100:]:
            collections_items.append(("audit_logs", aud.id, aud.model_dump()))

        ops_in_batch = 1
        for col_name, doc_id, data in collections_items:
            batch.set(self._col(col_name).document(doc_id), data)
            ops_in_batch += 1
            if ops_in_batch >= 400:
                batch.commit()
                batch = self._client.batch()
                ops_in_batch = 0

        if ops_in_batch > 0:
            batch.commit()

    def atomic_reserve_delivery(
        self,
        delivery_id: str,
        warehouse_id: str,
        vehicle_id: str,
        updated_delivery: DeliveryProposal,
        updated_warehouse: Warehouse,
        updated_vehicle: Vehicle,
    ) -> None:
        """Atomically persist approved delivery, warehouse stock deduction, and vehicle lock."""
        import google.cloud.firestore as firestore

        transaction = self._client.transaction()

        @firestore.transactional
        def _txn(txn: Any) -> None:
            dlv_ref = self._col("deliveries").document(delivery_id)
            wh_ref = self._col("warehouses").document(warehouse_id)
            veh_ref = self._col("vehicles").document(vehicle_id)

            dlv_snap = dlv_ref.get(transaction=txn)
            if dlv_snap.exists:
                current = dlv_snap.to_dict() or {}
                if current.get("status") != "PENDING_APPROVAL":
                    raise ValueError(
                        f"Delivery {delivery_id} already transitioned to {current.get('status')}"
                    )

            txn.set(dlv_ref, updated_delivery.model_dump())
            txn.set(wh_ref, updated_warehouse.model_dump())
            txn.set(veh_ref, updated_vehicle.model_dump())

        _txn(transaction)

    def list_audit_logs_paginated(self, limit: int = 20, offset: int = 0) -> List[AuditLogEntry]:
        """Retrieve ordered paginated audit entries directly from Firestore."""
        import google.cloud.firestore as firestore

        query = (
            self._col("audit_logs")
            .order_by("timestamp", direction=firestore.Query.DESCENDING)
            .offset(offset)
            .limit(limit)
        )
        return [AuditLogEntry.model_validate(d.to_dict()) for d in query.stream()]
