"""SQLAlchemy ORM models for persistent Ripple-Rescue state and audit trails."""

from sqlalchemy import Boolean, Float, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all database tables."""


class SchemaMigrationRow(Base):
    __tablename__ = "schema_migrations"

    version: Mapped[str] = mapped_column(String(64), primary_key=True)
    description: Mapped[str] = mapped_column(String(255))
    applied_at: Mapped[str] = mapped_column(String(64))


class ScenarioStateRow(Base):
    __tablename__ = "scenario_state"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    active_scenario_id: Mapped[str] = mapped_column(String(64))
    simulation_tick: Mapped[int] = mapped_column(Integer, default=0)
    last_run_at: Mapped[str] = mapped_column(String(64))
    pipeline_duration_ms: Mapped[float] = mapped_column(Float, default=0.0)
    weights_json: Mapped[str] = mapped_column(Text)


class EmergencyIncidentRow(Base):
    __tablename__ = "emergency_incidents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    incident_type: Mapped[str] = mapped_column(String(100))
    location_name: Mapped[str] = mapped_column(String(200))
    region: Mapped[str] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    severity_score: Mapped[float] = mapped_column(Float)
    affected_population: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32))
    notes: Mapped[str] = mapped_column(Text)
    created_at: Mapped[str] = mapped_column(String(64))
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    data_source: Mapped[str] = mapped_column(String(64))


class AffectedCommunityRow(Base):
    __tablename__ = "affected_communities"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), index=True)
    name: Mapped[str] = mapped_column(String(200))
    district: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    population: Mapped[int] = mapped_column(Integer)
    severity_score: Mapped[float] = mapped_column(Float)
    vulnerability_index: Mapped[float] = mapped_column(Float)
    available_supplies_json: Mapped[str] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    data_source: Mapped[str] = mapped_column(String(64))


class WarehouseRow(Base):
    __tablename__ = "warehouses"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    region: Mapped[str] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(120))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    initial_stock_json: Mapped[str] = mapped_column(Text)
    available_stock_json: Mapped[str] = mapped_column(Text)
    reserved_stock_json: Mapped[str] = mapped_column(Text)
    dispatched_stock_json: Mapped[str] = mapped_column(Text)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    data_source: Mapped[str] = mapped_column(String(64))


class VehicleRow(Base):
    __tablename__ = "vehicles"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    callsign: Mapped[str] = mapped_column(String(150))
    vehicle_type: Mapped[str] = mapped_column(String(80))
    driver_name: Mapped[str] = mapped_column(String(100))
    home_warehouse_id: Mapped[str] = mapped_column(String(64))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    capacity_kg: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32))
    assigned_delivery_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    breakdown_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    tracking_mode: Mapped[str] = mapped_column(String(32))


class HazardZoneRow(Base):
    __tablename__ = "hazard_zones"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    hazard_type: Mapped[str] = mapped_column(String(32))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    radius_km: Mapped[float] = mapped_column(Float)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    description: Mapped[str] = mapped_column(Text)
    is_simulated: Mapped[bool] = mapped_column(Boolean, default=True)
    data_source: Mapped[str] = mapped_column(String(64))


class DeliveryProposalRow(Base):
    __tablename__ = "delivery_proposals"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload_json: Mapped[str] = mapped_column(Text)


class OrchestrationRunRow(Base):
    __tablename__ = "orchestration_runs"

    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    scenario_id: Mapped[str] = mapped_column(String(64))
    triggered_by: Mapped[str] = mapped_column(String(80))
    started_at: Mapped[str] = mapped_column(String(64))
    completed_at: Mapped[str] = mapped_column(String(64))
    duration_ms: Mapped[float] = mapped_column(Float)
    status: Mapped[str] = mapped_column(String(32))
    agents_executed: Mapped[int] = mapped_column(Integer)
    proposals_generated: Mapped[int] = mapped_column(Integer)
    verification_passed: Mapped[bool] = mapped_column(Boolean)
    summary: Mapped[str] = mapped_column(Text)


class AuditLogRow(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    timestamp: Mapped[str] = mapped_column(String(64), index=True)
    actor: Mapped[str] = mapped_column(String(80))
    action: Mapped[str] = mapped_column(String(80))
    entity_type: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[str] = mapped_column(String(64))
    detail: Mapped[str] = mapped_column(Text)
