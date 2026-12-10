"""Database engine, session factory, and snapshot persistence repository."""

import json
from dataclasses import dataclass
from typing import List, Optional

from sqlalchemy import create_engine, delete, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.app.db.migrations import run_migrations
from backend.app.db.models import (
    AffectedCommunityRow,
    AuditLogRow,
    DeliveryProposalRow,
    EmergencyIncidentRow,
    HazardZoneRow,
    OrchestrationRunRow,
    ScenarioStateRow,
    VehicleRow,
    WarehouseRow,
)
from backend.app.models.domain import (
    AffectedCommunity,
    AgentStatus,
    AuditLogEntry,
    Coordinates,
    DeliveryProposal,
    DemandWeights,
    EmergencyIncident,
    HazardZone,
    IncidentLifecycleStatus,
    OrchestrationRunTrace,
    SupplyBundle,
    Vehicle,
    VehicleStatus,
    Warehouse,
)


@dataclass
class PersistedSnapshot:
    active_scenario_id: str
    simulation_tick: int
    last_run_at: str
    pipeline_duration_ms: float
    weights: DemandWeights
    emergency_incidents: List[EmergencyIncident]
    communities: List[AffectedCommunity]
    warehouses: List[Warehouse]
    vehicles: List[Vehicle]
    hazards: List[HazardZone]
    deliveries: List[DeliveryProposal]
    run_history: List[OrchestrationRunTrace]
    audit_log: List[AuditLogEntry]


class DatabaseRepository:
    """SQLAlchemy repository managing persistent state across SQLite or PostgreSQL."""

    def __init__(self, database_url: str) -> None:
        self.database_url = database_url
        connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
        self.engine: Engine = create_engine(
            database_url,
            connect_args=connect_args,
            future=True,
        )
        self.session_factory = sessionmaker(
            bind=self.engine, expire_on_commit=False, class_=Session
        )
        run_migrations(self.engine)

    @property
    def backend_label(self) -> str:
        if self.database_url.startswith("sqlite"):
            return "sqlite-persistent-local"
        return "postgresql-persistent"

    def load_snapshot(self) -> Optional[PersistedSnapshot]:
        """Load persisted domain entities from database, or return None if unseeded."""
        with self.session_factory() as session:
            meta = session.get(ScenarioStateRow, 1)
            if meta is None:
                return None

            inc_rows = session.scalars(select(EmergencyIncidentRow)).all()
            comm_rows = session.scalars(select(AffectedCommunityRow)).all()
            wh_rows = session.scalars(select(WarehouseRow)).all()
            veh_rows = session.scalars(select(VehicleRow)).all()
            hz_rows = session.scalars(select(HazardZoneRow)).all()
            dlv_rows = session.scalars(select(DeliveryProposalRow)).all()
            run_rows = session.scalars(select(OrchestrationRunRow)).all()
            audit_rows = session.scalars(select(AuditLogRow)).all()

            emergency_incidents = [
                EmergencyIncident(
                    id=r.id,
                    title=r.title,
                    incident_type=r.incident_type,
                    location_name=r.location_name,
                    region=r.region,
                    country=r.country,
                    coordinates=Coordinates(lat=r.lat, lon=r.lon),
                    severity_score=r.severity_score,
                    affected_population=r.affected_population,
                    status=IncidentLifecycleStatus(r.status),
                    notes=r.notes,
                    created_at=r.created_at,
                    is_simulated=r.is_simulated,
                    data_source="scenario-sample"
                    if r.data_source == "scenario-sample"
                    else "manual-entry",
                )
                for r in inc_rows
            ]

            communities = [
                AffectedCommunity(
                    id=r.id,
                    incident_id=r.incident_id,
                    name=r.name,
                    district=r.district,
                    coordinates=Coordinates(lat=r.lat, lon=r.lon),
                    population=r.population,
                    severity_score=r.severity_score,
                    vulnerability_index=r.vulnerability_index,
                    available_supplies=SupplyBundle.model_validate_json(r.available_supplies_json),
                    notes=r.notes,
                    is_simulated=r.is_simulated,
                    data_source="scenario-sample"
                    if r.data_source == "scenario-sample"
                    else "manual-entry",
                )
                for r in comm_rows
            ]

            warehouses = [
                Warehouse(
                    id=r.id,
                    name=r.name,
                    region=r.region,
                    country=r.country,
                    coordinates=Coordinates(lat=r.lat, lon=r.lon),
                    initial_stock=SupplyBundle.model_validate_json(r.initial_stock_json),
                    available_stock=SupplyBundle.model_validate_json(r.available_stock_json),
                    reserved_stock=SupplyBundle.model_validate_json(r.reserved_stock_json),
                    dispatched_stock=SupplyBundle.model_validate_json(r.dispatched_stock_json),
                    is_simulated=r.is_simulated,
                    data_source="scenario-sample"
                    if r.data_source == "scenario-sample"
                    else "manual-entry",
                )
                for r in wh_rows
            ]

            vehicles = [
                Vehicle(
                    id=r.id,
                    callsign=r.callsign,
                    vehicle_type=r.vehicle_type,
                    driver_name=r.driver_name,
                    home_warehouse_id=r.home_warehouse_id,
                    coordinates=Coordinates(lat=r.lat, lon=r.lon),
                    capacity_kg=r.capacity_kg,
                    status=VehicleStatus(r.status),
                    assigned_delivery_id=r.assigned_delivery_id,
                    breakdown_reason=r.breakdown_reason,
                    is_simulated=r.is_simulated,
                    tracking_mode="simulated-position"
                    if r.tracking_mode == "simulated-position"
                    else "depot-standby",
                )
                for r in veh_rows
            ]

            hazards = [
                HazardZone(
                    id=r.id,
                    name=r.name,
                    hazard_type=(
                        r.hazard_type
                        if r.hazard_type
                        in ("road_closure", "flood_zone", "landslide", "storm_surge")
                        else "road_closure"
                    ),
                    coordinates=Coordinates(lat=r.lat, lon=r.lon),
                    radius_km=r.radius_km,
                    active=r.active,
                    description=r.description,
                    is_simulated=r.is_simulated,
                    data_source="scenario-sample"
                    if r.data_source == "scenario-sample"
                    else "manual-entry",
                )
                for r in hz_rows
            ]

            deliveries = [DeliveryProposal.model_validate_json(r.payload_json) for r in dlv_rows]

            run_history = [
                OrchestrationRunTrace(
                    run_id=r.run_id,
                    scenario_id=r.scenario_id,
                    triggered_by=r.triggered_by,
                    started_at=r.started_at,
                    completed_at=r.completed_at,
                    duration_ms=r.duration_ms,
                    status=AgentStatus(r.status),
                    agents_executed=r.agents_executed,
                    proposals_generated=r.proposals_generated,
                    verification_passed=r.verification_passed,
                    summary=r.summary,
                )
                for r in run_rows
            ]

            audit_log = [
                AuditLogEntry(
                    id=r.id,
                    timestamp=r.timestamp,
                    actor=r.actor,
                    action=r.action,
                    entity_type=r.entity_type,
                    entity_id=r.entity_id,
                    detail=r.detail,
                )
                for r in audit_rows
            ]

            return PersistedSnapshot(
                active_scenario_id=meta.active_scenario_id,
                simulation_tick=meta.simulation_tick,
                last_run_at=meta.last_run_at,
                pipeline_duration_ms=meta.pipeline_duration_ms,
                weights=DemandWeights.model_validate_json(meta.weights_json),
                emergency_incidents=emergency_incidents,
                communities=communities,
                warehouses=warehouses,
                vehicles=vehicles,
                hazards=hazards,
                deliveries=deliveries,
                run_history=run_history,
                audit_log=audit_log,
            )

    def save_snapshot(self, snapshot: PersistedSnapshot) -> None:
        """Persist current operational snapshot atomically in a single transaction."""
        with self.session_factory() as session:
            for model_cls in (
                ScenarioStateRow,
                EmergencyIncidentRow,
                AffectedCommunityRow,
                WarehouseRow,
                VehicleRow,
                HazardZoneRow,
                DeliveryProposalRow,
                OrchestrationRunRow,
                AuditLogRow,
            ):
                session.execute(delete(model_cls))

            session.add(
                ScenarioStateRow(
                    id=1,
                    active_scenario_id=snapshot.active_scenario_id,
                    simulation_tick=snapshot.simulation_tick,
                    last_run_at=snapshot.last_run_at,
                    pipeline_duration_ms=snapshot.pipeline_duration_ms,
                    weights_json=json.dumps(snapshot.weights.model_dump()),
                )
            )

            for inc in snapshot.emergency_incidents:
                session.add(
                    EmergencyIncidentRow(
                        id=inc.id,
                        title=inc.title,
                        incident_type=inc.incident_type,
                        location_name=inc.location_name,
                        region=inc.region,
                        country=inc.country,
                        lat=inc.coordinates.lat,
                        lon=inc.coordinates.lon,
                        severity_score=inc.severity_score,
                        affected_population=inc.affected_population,
                        status=inc.status.value,
                        notes=inc.notes,
                        created_at=inc.created_at,
                        is_simulated=inc.is_simulated,
                        data_source=inc.data_source,
                    )
                )

            for comm in snapshot.communities:
                session.add(
                    AffectedCommunityRow(
                        id=comm.id,
                        incident_id=comm.incident_id,
                        name=comm.name,
                        district=comm.district,
                        lat=comm.coordinates.lat,
                        lon=comm.coordinates.lon,
                        population=comm.population,
                        severity_score=comm.severity_score,
                        vulnerability_index=comm.vulnerability_index,
                        available_supplies_json=comm.available_supplies.model_dump_json(),
                        notes=comm.notes,
                        is_simulated=comm.is_simulated,
                        data_source=comm.data_source,
                    )
                )

            for wh in snapshot.warehouses:
                session.add(
                    WarehouseRow(
                        id=wh.id,
                        name=wh.name,
                        region=wh.region,
                        country=wh.country,
                        lat=wh.coordinates.lat,
                        lon=wh.coordinates.lon,
                        initial_stock_json=wh.initial_stock.model_dump_json(),
                        available_stock_json=wh.available_stock.model_dump_json(),
                        reserved_stock_json=wh.reserved_stock.model_dump_json(),
                        dispatched_stock_json=wh.dispatched_stock.model_dump_json(),
                        is_simulated=wh.is_simulated,
                        data_source=wh.data_source,
                    )
                )

            for veh in snapshot.vehicles:
                session.add(
                    VehicleRow(
                        id=veh.id,
                        callsign=veh.callsign,
                        vehicle_type=veh.vehicle_type,
                        driver_name=veh.driver_name,
                        home_warehouse_id=veh.home_warehouse_id,
                        lat=veh.coordinates.lat,
                        lon=veh.coordinates.lon,
                        capacity_kg=veh.capacity_kg,
                        status=veh.status.value,
                        assigned_delivery_id=veh.assigned_delivery_id,
                        breakdown_reason=veh.breakdown_reason,
                        is_simulated=veh.is_simulated,
                        tracking_mode=veh.tracking_mode,
                    )
                )

            for hz in snapshot.hazards:
                session.add(
                    HazardZoneRow(
                        id=hz.id,
                        name=hz.name,
                        hazard_type=hz.hazard_type,
                        lat=hz.coordinates.lat,
                        lon=hz.coordinates.lon,
                        radius_km=hz.radius_km,
                        active=hz.active,
                        description=hz.description,
                        is_simulated=hz.is_simulated,
                        data_source=hz.data_source,
                    )
                )

            for dlv in snapshot.deliveries:
                session.add(DeliveryProposalRow(id=dlv.id, payload_json=dlv.model_dump_json()))

            for run in snapshot.run_history[-25:]:
                session.add(
                    OrchestrationRunRow(
                        run_id=run.run_id,
                        scenario_id=run.scenario_id,
                        triggered_by=run.triggered_by,
                        started_at=run.started_at,
                        completed_at=run.completed_at,
                        duration_ms=run.duration_ms,
                        status=run.status.value,
                        agents_executed=run.agents_executed,
                        proposals_generated=run.proposals_generated,
                        verification_passed=run.verification_passed,
                        summary=run.summary,
                    )
                )

            for entry in snapshot.audit_log[-100:]:
                session.add(
                    AuditLogRow(
                        id=entry.id,
                        timestamp=entry.timestamp,
                        actor=entry.actor,
                        action=entry.action,
                        entity_type=entry.entity_type,
                        entity_id=entry.entity_id,
                        detail=entry.detail,
                    )
                )

            session.commit()

    def list_audit_logs_paginated(self, limit: int = 20, offset: int = 0) -> List[AuditLogEntry]:
        """Return paginated audit log entries ordered newest-first."""
        with self.session_factory() as session:
            stmt = (
                select(AuditLogRow)
                .order_by(AuditLogRow.timestamp.desc())
                .offset(max(0, offset))
                .limit(max(1, min(limit, 100)))
            )
            rows = session.scalars(stmt).all()
            return [
                AuditLogEntry(
                    id=r.id,
                    timestamp=r.timestamp,
                    actor=r.actor,
                    action=r.action,
                    entity_type=r.entity_type,
                    entity_id=r.entity_id,
                    detail=r.detail,
                )
                for r in rows
            ]
