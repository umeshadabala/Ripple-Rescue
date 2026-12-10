"""Initial simulated flood emergency scenario for Vijayawada-Krishna district, Andhra Pradesh."""

from typing import List

from backend.app.models.domain import (
    CommunityIncident,
    Coordinates,
    HazardZone,
    SupplyBundle,
    Vehicle,
    VehicleStatus,
    Warehouse,
)


def build_initial_communities() -> List[CommunityIncident]:
    """Return the three simulated flood-affected communities in Krishna district."""
    return [
        CommunityIncident(
            id="COMM-01",
            name="Bhavanipuram Riverside Ward",
            district="Vijayawada West, Krishna",
            coordinates=Coordinates(lat=16.5194, lon=80.5948),
            population=4800,
            severity_score=0.92,
            vulnerability_index=0.85,
            available_supplies=SupplyBundle(
                water_liters=400, food_packs=150, medical_kits=15
            ),
            incident_type="Riverine Flood Inundation (Simulated)",
            status="CRITICAL_RESPONSE",
            notes=(
                "Low-lying Krishna riverbank sector immediately northwest of Prakasham Barrage; "
                "high share of elderly and infants in temporary elevated shelters."
            ),
            is_simulated=True,
        ),
        CommunityIncident(
            id="COMM-02",
            name="Patamata & Benz Circle East",
            district="Vijayawada Central, Krishna",
            coordinates=Coordinates(lat=16.4955, lon=80.6598),
            population=6200,
            severity_score=0.74,
            vulnerability_index=0.68,
            available_supplies=SupplyBundle(
                water_liters=1200, food_packs=500, medical_kits=40
            ),
            incident_type="Urban Drainage & Canal Overflow (Simulated)",
            status="HIGH_PRIORITY",
            notes=(
                "High-density urban relief camp zone near Bandar Canal; arterial east-west corridor "
                "partially passable for heavy trucks."
            ),
            is_simulated=True,
        ),
        CommunityIncident(
            id="COMM-03",
            name="Ibrahimpatnam Ferry Sector",
            district="Ibrahimpatnam Mandal, Krishna",
            coordinates=Coordinates(lat=16.5882, lon=80.5256),
            population=3100,
            severity_score=0.84,
            vulnerability_index=0.78,
            available_supplies=SupplyBundle(
                water_liters=300, food_packs=120, medical_kits=10
            ),
            incident_type="Upstream Backwater Surge (Simulated)",
            status="HIGH_PRIORITY",
            notes=(
                "Northwestern riverside settlement with disrupted power and clinic stock depletion; "
                "requires high-clearance access via NH-65 northern approaches."
            ),
            is_simulated=True,
        ),
    ]


def build_initial_warehouses() -> List[Warehouse]:
    """Return the two simulated regional relief supply warehouses."""
    return [
        Warehouse(
            id="WH-01",
            name="Gannavaram Regional Relief Hub",
            coordinates=Coordinates(lat=16.5309, lon=80.7968),
            initial_stock=SupplyBundle(
                water_liters=16000, food_packs=5200, medical_kits=220
            ),
            available_stock=SupplyBundle(
                water_liters=16000, food_packs=5200, medical_kits=220
            ),
            is_simulated=True,
        ),
        Warehouse(
            id="WH-02",
            name="Mangalagiri Central Depot",
            coordinates=Coordinates(lat=16.4307, lon=80.5681),
            initial_stock=SupplyBundle(
                water_liters=13000, food_packs=4300, medical_kits=190
            ),
            available_stock=SupplyBundle(
                water_liters=13000, food_packs=4300, medical_kits=190
            ),
            is_simulated=True,
        ),
    ]


def build_initial_vehicles() -> List[Vehicle]:
    """Return the five simulated response vehicles, including one unavailable unit."""
    return [
        Vehicle(
            id="VEH-01",
            callsign="AP-16-RR-101 (Heavy Relief Truck)",
            vehicle_type="Heavy Cargo Truck",
            home_warehouse_id="WH-02",
            coordinates=Coordinates(lat=16.4320, lon=80.5695),
            capacity_kg=9000.0,
            status=VehicleStatus.AVAILABLE,
            is_simulated=True,
        ),
        Vehicle(
            id="VEH-02",
            callsign="AP-16-RR-102 (4x4 High-Clearance Unimog)",
            vehicle_type="All-Terrain Flood Truck",
            home_warehouse_id="WH-02",
            coordinates=Coordinates(lat=16.4295, lon=80.5670),
            capacity_kg=5500.0,
            status=VehicleStatus.AVAILABLE,
            is_simulated=True,
        ),
        Vehicle(
            id="VEH-03",
            callsign="AP-16-RR-201 (Water & Ration Carrier)",
            vehicle_type="Logistics Tanker Truck",
            home_warehouse_id="WH-01",
            coordinates=Coordinates(lat=16.5320, lon=80.7955),
            capacity_kg=10000.0,
            status=VehicleStatus.AVAILABLE,
            is_simulated=True,
        ),
        Vehicle(
            id="VEH-04",
            callsign="AP-16-RR-202 (Rapid Medical Van)",
            vehicle_type="Medical Response Van",
            home_warehouse_id="WH-01",
            coordinates=Coordinates(lat=16.5300, lon=80.7980),
            capacity_kg=3500.0,
            status=VehicleStatus.AVAILABLE,
            is_simulated=True,
        ),
        Vehicle(
            id="VEH-05",
            callsign="AP-16-RR-203 (Regional Supply Carrier)",
            vehicle_type="Medium Logistics Truck",
            home_warehouse_id="WH-01",
            coordinates=Coordinates(lat=16.5290, lon=80.7960),
            capacity_kg=8000.0,
            status=VehicleStatus.UNAVAILABLE,
            breakdown_reason="Simulated initial availability change: axle inspection after floodwater ford",
            is_simulated=True,
        ),
    ]


def build_initial_hazards() -> List[HazardZone]:
    """Return simulated road closure / hazard zones in Vijayawada-Krishna."""
    return [
        HazardZone(
            id="HZ-01",
            name="Prakasham Barrage Causeway Closure",
            hazard_type="road_closure",
            coordinates=Coordinates(lat=16.4980, lon=80.5960),
            radius_km=1.25,
            active=True,
            description=(
                "Simulated floodwater overtopping across Prakasham Barrage roadway; "
                "cross-river freight must divert via Kanaka Durga Varadhi or northern hubs."
            ),
            is_simulated=True,
        ),
        HazardZone(
            id="HZ-02",
            name="NH-65 Gollapudi Underpass Waterlogging",
            hazard_type="road_closure",
            coordinates=Coordinates(lat=16.5485, lon=80.5780),
            radius_km=0.9,
            active=False,
            description=(
                "Optional simulated arterial closure along NH-65 between Vijayawada West and Ibrahimpatnam."
            ),
            is_simulated=True,
        ),
    ]
