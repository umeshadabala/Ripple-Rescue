"""Selectable multi-location sample scenarios (India + International) explicitly tagged as simulated."""

from dataclasses import dataclass
from typing import Dict, List

from backend.app.models.domain import (
    AffectedCommunity,
    Coordinates,
    EmergencyIncident,
    HazardZone,
    IncidentLifecycleStatus,
    ScenarioSummary,
    SupplyBundle,
    Vehicle,
    VehicleStatus,
    Warehouse,
)


@dataclass
class ScenarioSeed:
    summary: ScenarioSummary
    emergency_incidents: List[EmergencyIncident]
    communities: List[AffectedCommunity]
    warehouses: List[Warehouse]
    vehicles: List[Vehicle]
    hazards: List[HazardZone]


def _vijayawada_seed() -> ScenarioSeed:
    return ScenarioSeed(
        summary=ScenarioSummary(
            id="vijayawada-flood",
            name="Vijayawada-Krishna Riverine Flood",
            region="Andhra Pradesh",
            country="India",
            incident_type="Monsoon Flood Response",
            description=(
                "Simulated riverine flood and urban canal overflow across Vijayawada-Krishna "
                "with Prakasham Barrage causeway closure and competing multi-incident supply demand."
            ),
            center=Coordinates(lat=16.5100, lon=80.6400),
            is_simulated=True,
        ),
        emergency_incidents=[
            EmergencyIncident(
                id="INC-VJ-01",
                title="Krishna Riverbank Flood Inundation",
                incident_type="Riverine Flood",
                location_name="Bhavanipuram & Ibrahimpatnam",
                region="Andhra Pradesh",
                country="India",
                coordinates=Coordinates(lat=16.5350, lon=80.5750),
                severity_score=0.90,
                affected_population=7900,
                status=IncidentLifecycleStatus.ACTIVE,
                notes="Simulated river embankment breach impacting riverside wards northwest of barrage.",
                is_simulated=True,
                data_source="scenario-sample",
            ),
            EmergencyIncident(
                id="INC-VJ-02",
                title="Bandar Canal Urban Drainage Overflow",
                incident_type="Urban Flood",
                location_name="Patamata & Benz Circle East",
                region="Andhra Pradesh",
                country="India",
                coordinates=Coordinates(lat=16.4955, lon=80.6598),
                severity_score=0.74,
                affected_population=6200,
                status=IncidentLifecycleStatus.ACTIVE,
                notes="Simulated canal backflow affecting urban relief shelters.",
                is_simulated=True,
                data_source="scenario-sample",
            ),
        ],
        communities=[
            AffectedCommunity(
                id="COMM-01",
                incident_id="INC-VJ-01",
                name="Bhavanipuram Riverside Ward",
                district="Vijayawada West, Krishna",
                coordinates=Coordinates(lat=16.5194, lon=80.5948),
                population=4800,
                severity_score=0.92,
                vulnerability_index=0.85,
                available_supplies=SupplyBundle(water_liters=400, food_packs=150, medical_kits=15),
                notes="Low-lying Krishna riverbank sector; elevated elderly and infant shelter load.",
                is_simulated=True,
            ),
            AffectedCommunity(
                id="COMM-02",
                incident_id="INC-VJ-02",
                name="Patamata & Benz Circle East",
                district="Vijayawada Central, Krishna",
                coordinates=Coordinates(lat=16.4955, lon=80.6598),
                population=6200,
                severity_score=0.74,
                vulnerability_index=0.68,
                available_supplies=SupplyBundle(water_liters=1200, food_packs=500, medical_kits=40),
                notes="Dense urban relief camp near Bandar Canal.",
                is_simulated=True,
            ),
            AffectedCommunity(
                id="COMM-03",
                incident_id="INC-VJ-01",
                name="Ibrahimpatnam Ferry Sector",
                district="Ibrahimpatnam Mandal, Krishna",
                coordinates=Coordinates(lat=16.5882, lon=80.5256),
                population=3100,
                severity_score=0.84,
                vulnerability_index=0.78,
                available_supplies=SupplyBundle(water_liters=300, food_packs=120, medical_kits=10),
                notes="Upstream backwater settlement with disrupted clinic stock.",
                is_simulated=True,
            ),
        ],
        warehouses=[
            Warehouse(
                id="WH-01",
                name="Gannavaram Regional Relief Hub",
                region="Andhra Pradesh",
                country="India",
                coordinates=Coordinates(lat=16.5309, lon=80.7968),
                initial_stock=SupplyBundle(water_liters=16000, food_packs=5200, medical_kits=220),
                available_stock=SupplyBundle(water_liters=16000, food_packs=5200, medical_kits=220),
                is_simulated=True,
            ),
            Warehouse(
                id="WH-02",
                name="Mangalagiri Central Depot",
                region="Andhra Pradesh",
                country="India",
                coordinates=Coordinates(lat=16.4307, lon=80.5681),
                initial_stock=SupplyBundle(water_liters=13000, food_packs=4300, medical_kits=190),
                available_stock=SupplyBundle(water_liters=13000, food_packs=4300, medical_kits=190),
                is_simulated=True,
            ),
        ],
        vehicles=[
            Vehicle(
                id="VEH-01",
                callsign="AP-16-RR-101 (Heavy Relief Truck)",
                vehicle_type="Heavy Cargo Truck",
                driver_name="R. Rao",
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
                driver_name="S. Reddy",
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
                driver_name="K. Kumar",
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
                driver_name="M. Devi",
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
                driver_name="P. Naidu",
                home_warehouse_id="WH-01",
                coordinates=Coordinates(lat=16.5290, lon=80.7960),
                capacity_kg=8000.0,
                status=VehicleStatus.UNAVAILABLE,
                breakdown_reason="Simulated axle inspection after floodwater ford",
                is_simulated=True,
            ),
        ],
        hazards=[
            HazardZone(
                id="HZ-01",
                name="Prakasham Barrage Causeway Closure",
                hazard_type="road_closure",
                coordinates=Coordinates(lat=16.4980, lon=80.5960),
                radius_km=1.25,
                active=True,
                description="Simulated floodwater overtopping across Prakasham Barrage roadway.",
                is_simulated=True,
            ),
            HazardZone(
                id="HZ-02",
                name="NH-65 Gollapudi Underpass Waterlogging",
                hazard_type="road_closure",
                coordinates=Coordinates(lat=16.5485, lon=80.5780),
                radius_km=0.9,
                active=False,
                description="Optional simulated arterial closure along NH-65 northern approach.",
                is_simulated=True,
            ),
        ],
    )


def _himachal_seed() -> ScenarioSeed:
    return ScenarioSeed(
        summary=ScenarioSummary(
            id="himachal-cyclone",
            name="Himachal Beas Cloudburst & Landslide",
            region="Himachal Pradesh",
            country="India",
            incident_type="Severe Weather & Mountain Landslide",
            description=(
                "Simulated severe monsoon cloudburst across Mandi and Kullu Valley with NH-3 gorge "
                "landslide blockage and high-altitude medical supply priority."
            ),
            center=Coordinates(lat=31.7100, lon=76.9800),
            is_simulated=True,
        ),
        emergency_incidents=[
            EmergencyIncident(
                id="INC-HP-01",
                title="Beas Basin Cloudburst Flash Flood",
                incident_type="Severe Weather / Flash Flood",
                location_name="Mandi & Pandoh Gorge",
                region="Himachal Pradesh",
                country="India",
                coordinates=Coordinates(lat=31.7087, lon=76.9320),
                severity_score=0.88,
                affected_population=4200,
                status=IncidentLifecycleStatus.ACTIVE,
                notes="Simulated cloudburst surge cutting off valley settlements along NH-3.",
                is_simulated=True,
                data_source="scenario-sample",
            ),
            EmergencyIncident(
                id="INC-HP-02",
                title="Kullu Valley Road Isolation",
                incident_type="Landslide / Severe Weather",
                location_name="Bhuntar & Aut Sector",
                region="Himachal Pradesh",
                country="India",
                coordinates=Coordinates(lat=31.8850, lon=77.1450),
                severity_score=0.82,
                affected_population=3400,
                status=IncidentLifecycleStatus.ACTIVE,
                notes="Simulated slope failure isolating medical clinics in southern Kullu corridor.",
                is_simulated=True,
                data_source="scenario-sample",
            ),
        ],
        communities=[
            AffectedCommunity(
                id="COMM-HP-01",
                incident_id="INC-HP-01",
                name="Pandoh Valley Shelter Zone",
                district="Mandi District, HP",
                coordinates=Coordinates(lat=31.6710, lon=77.0530),
                population=2200,
                severity_score=0.90,
                vulnerability_index=0.84,
                available_supplies=SupplyBundle(water_liters=200, food_packs=100, medical_kits=8),
                notes="Simulated isolated riverside camp requiring rapid trauma & water kits.",
                is_simulated=True,
            ),
            AffectedCommunity(
                id="COMM-HP-02",
                incident_id="INC-HP-01",
                name="Mandi Town Relief Staging",
                district="Mandi District, HP",
                coordinates=Coordinates(lat=31.7087, lon=76.9320),
                population=2000,
                severity_score=0.72,
                vulnerability_index=0.65,
                available_supplies=SupplyBundle(water_liters=600, food_packs=250, medical_kits=20),
                notes="Town staging shelter along Beas terrace.",
                is_simulated=True,
            ),
            AffectedCommunity(
                id="COMM-HP-03",
                incident_id="INC-HP-02",
                name="Bhuntar Airfield Emergency Camp",
                district="Kullu District, HP",
                coordinates=Coordinates(lat=31.8768, lon=77.1544),
                population=3400,
                severity_score=0.82,
                vulnerability_index=0.76,
                available_supplies=SupplyBundle(water_liters=450, food_packs=180, medical_kits=14),
                notes="Stranded travelers and valley residents awaiting overland replenishment.",
                is_simulated=True,
            ),
        ],
        warehouses=[
            Warehouse(
                id="WH-HP-01",
                name="Sundernagar Mountain Relief Depot",
                region="Himachal Pradesh",
                country="India",
                coordinates=Coordinates(lat=31.5318, lon=76.8902),
                initial_stock=SupplyBundle(water_liters=11000, food_packs=4000, medical_kits=180),
                available_stock=SupplyBundle(water_liters=11000, food_packs=4000, medical_kits=180),
                is_simulated=True,
            ),
            Warehouse(
                id="WH-HP-02",
                name="Bilaspur Highway Logistics Hub",
                region="Himachal Pradesh",
                country="India",
                coordinates=Coordinates(lat=31.3396, lon=76.7623),
                initial_stock=SupplyBundle(water_liters=9000, food_packs=3500, medical_kits=140),
                available_stock=SupplyBundle(water_liters=9000, food_packs=3500, medical_kits=140),
                is_simulated=True,
            ),
        ],
        vehicles=[
            Vehicle(
                id="VEH-HP-01",
                callsign="HP-33-RR-01 (4x4 Mountain Truck)",
                vehicle_type="4x4 Mountain Carrier",
                driver_name="A. Thakur",
                home_warehouse_id="WH-HP-01",
                coordinates=Coordinates(lat=31.5325, lon=76.8910),
                capacity_kg=5000.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
            Vehicle(
                id="VEH-HP-02",
                callsign="HP-33-RR-02 (Rapid Medical 4x4)",
                vehicle_type="All-Terrain Medical Van",
                driver_name="N. Sharma",
                home_warehouse_id="WH-HP-01",
                coordinates=Coordinates(lat=31.5310, lon=76.8890),
                capacity_kg=3200.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
            Vehicle(
                id="VEH-HP-03",
                callsign="HP-24-RR-03 (Heavy Highway Carrier)",
                vehicle_type="Medium Logistics Truck",
                driver_name="V. Chauhan",
                home_warehouse_id="WH-HP-02",
                coordinates=Coordinates(lat=31.3400, lon=76.7630),
                capacity_kg=7500.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
            Vehicle(
                id="VEH-HP-04",
                callsign="HP-24-RR-04 (Reserve Tanker)",
                vehicle_type="Water Carrier",
                driver_name="D. Verma",
                home_warehouse_id="WH-HP-02",
                coordinates=Coordinates(lat=31.3385, lon=76.7615),
                capacity_kg=6000.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
        ],
        hazards=[
            HazardZone(
                id="HZ-HP-01",
                name="Pandoh Gorge Rockslide Closure",
                hazard_type="landslide",
                coordinates=Coordinates(lat=31.6850, lon=77.0150),
                radius_km=1.4,
                active=True,
                description="Simulated rockfall blocking direct gorge transit along NH-3.",
                is_simulated=True,
            ),
        ],
    )


def _manila_seed() -> ScenarioSeed:
    return ScenarioSeed(
        summary=ScenarioSummary(
            id="manila-typhoon",
            name="Metro Manila & Marikina Typhoon Surge",
            region="National Capital Region",
            country="Philippines",
            incident_type="Typhoon Flood Response",
            description=(
                "Simulated typhoon flood scenario across Marikina River Basin and Pasig-Cainta "
                "with Marcos Highway flood closure and dual urban logistics hubs."
            ),
            center=Coordinates(lat=14.6150, lon=121.0750),
            is_simulated=True,
        ),
        emergency_incidents=[
            EmergencyIncident(
                id="INC-PH-01",
                title="Marikina River Basin Overflow",
                incident_type="Typhoon Riverine Flood",
                location_name="Marikina & Tumana",
                region="Metro Manila",
                country="Philippines",
                coordinates=Coordinates(lat=14.6507, lon=121.1029),
                severity_score=0.91,
                affected_population=8500,
                status=IncidentLifecycleStatus.ACTIVE,
                notes="Simulated river alarm level 3 inundation across low-lying Marikina barangays.",
                is_simulated=True,
                data_source="scenario-sample",
            ),
            EmergencyIncident(
                id="INC-PH-02",
                title="Pasig-Cainta Floodplain Surge",
                incident_type="Urban Typhoon Flooding",
                location_name="Pasig & Cainta",
                region="Metro Manila / Rizal",
                country="Philippines",
                coordinates=Coordinates(lat=14.5764, lon=121.0851),
                severity_score=0.77,
                affected_population=5900,
                status=IncidentLifecycleStatus.ACTIVE,
                notes="Simulated arterial flooding affecting eastern evacuation centers.",
                is_simulated=True,
                data_source="scenario-sample",
            ),
        ],
        communities=[
            AffectedCommunity(
                id="COMM-PH-01",
                incident_id="INC-PH-01",
                name="Provident Village Marikina",
                district="Marikina City, NCR",
                coordinates=Coordinates(lat=14.6292, lon=121.0938),
                population=4600,
                severity_score=0.92,
                vulnerability_index=0.86,
                available_supplies=SupplyBundle(water_liters=350, food_packs=140, medical_kits=12),
                notes="Simulated high-depth residential flood sector.",
                is_simulated=True,
            ),
            AffectedCommunity(
                id="COMM-PH-02",
                incident_id="INC-PH-01",
                name="Barangay Tumana Evac Center",
                district="Marikina City, NCR",
                coordinates=Coordinates(lat=14.6562, lon=121.0985),
                population=3900,
                severity_score=0.83,
                vulnerability_index=0.78,
                available_supplies=SupplyBundle(water_liters=500, food_packs=200, medical_kits=18),
                notes="School evacuation shelter near Marikina River bend.",
                is_simulated=True,
            ),
            AffectedCommunity(
                id="COMM-PH-03",
                incident_id="INC-PH-02",
                name="Cainta Junction Relief Hub",
                district="Cainta, Rizal",
                coordinates=Coordinates(lat=14.5815, lon=121.1162),
                population=5900,
                severity_score=0.77,
                vulnerability_index=0.70,
                available_supplies=SupplyBundle(water_liters=900, food_packs=400, medical_kits=28),
                notes="Eastern metro junction relief distribution point.",
                is_simulated=True,
            ),
        ],
        warehouses=[
            Warehouse(
                id="WH-PH-01",
                name="Quezon City Regional Relief Depot",
                region="Metro Manila",
                country="Philippines",
                coordinates=Coordinates(lat=14.6760, lon=121.0437),
                initial_stock=SupplyBundle(water_liters=15000, food_packs=5500, medical_kits=210),
                available_stock=SupplyBundle(water_liters=15000, food_packs=5500, medical_kits=210),
                is_simulated=True,
            ),
            Warehouse(
                id="WH-PH-02",
                name="Taguig National Logistics Center",
                region="Metro Manila",
                country="Philippines",
                coordinates=Coordinates(lat=14.5176, lon=121.0509),
                initial_stock=SupplyBundle(water_liters=14000, food_packs=4900, medical_kits=190),
                available_stock=SupplyBundle(water_liters=14000, food_packs=4900, medical_kits=190),
                is_simulated=True,
            ),
        ],
        vehicles=[
            Vehicle(
                id="VEH-PH-01",
                callsign="NCR-RR-01 (High-Water Carrier)",
                vehicle_type="6x6 Flood Truck",
                driver_name="J. Santos",
                home_warehouse_id="WH-PH-01",
                coordinates=Coordinates(lat=14.6755, lon=121.0445),
                capacity_kg=9500.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
            Vehicle(
                id="VEH-PH-02",
                callsign="NCR-RR-02 (Rapid Medical Van)",
                vehicle_type="Medical Response Van",
                driver_name="M. Reyes",
                home_warehouse_id="WH-PH-01",
                coordinates=Coordinates(lat=14.6768, lon=121.0430),
                capacity_kg=3800.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
            Vehicle(
                id="VEH-PH-03",
                callsign="NCR-RR-03 (Heavy Relief Truck)",
                vehicle_type="Heavy Logistics Truck",
                driver_name="C. Cruz",
                home_warehouse_id="WH-PH-02",
                coordinates=Coordinates(lat=14.5180, lon=121.0515),
                capacity_kg=9000.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
            Vehicle(
                id="VEH-PH-04",
                callsign="NCR-RR-04 (Water Tanker)",
                vehicle_type="Potable Water Tanker",
                driver_name="L. Bautista",
                home_warehouse_id="WH-PH-02",
                coordinates=Coordinates(lat=14.5170, lon=121.0500),
                capacity_kg=7000.0,
                status=VehicleStatus.AVAILABLE,
                is_simulated=True,
            ),
        ],
        hazards=[
            HazardZone(
                id="HZ-PH-01",
                name="Marcos Highway Flooded Underpass",
                hazard_type="road_closure",
                coordinates=Coordinates(lat=14.6215, lon=121.0965),
                radius_km=1.1,
                active=True,
                description="Simulated flood submersion closing Marcos Highway corridor.",
                is_simulated=True,
            ),
        ],
    )


SCENARIO_BUILDERS = {
    "vijayawada-flood": _vijayawada_seed,
    "himachal-cyclone": _himachal_seed,
    "manila-typhoon": _manila_seed,
}


def list_scenarios() -> List[ScenarioSummary]:
    """Return metadata for all selectable demonstration scenarios."""
    return [builder().summary for builder in SCENARIO_BUILDERS.values()]


def build_scenario(scenario_id: str) -> ScenarioSeed:
    """Instantiate a fresh copy of the requested scenario seed."""
    builder = SCENARIO_BUILDERS.get(scenario_id)
    if builder is None:
        raise KeyError(f"Unknown scenario '{scenario_id}'")
    return builder()


# Backward-compatible helpers used by tests
def build_initial_communities() -> List[AffectedCommunity]:
    return _vijayawada_seed().communities


def build_initial_warehouses() -> List[Warehouse]:
    return _vijayawada_seed().warehouses


def build_initial_vehicles() -> List[Vehicle]:
    return _vijayawada_seed().vehicles


def build_initial_hazards() -> List[HazardZone]:
    return _vijayawada_seed().hazards


def get_scenario_registry() -> Dict[str, ScenarioSummary]:
    return {s.id: s for s in list_scenarios()}
