from typing import Optional

from pydantic import BaseModel

from nammavoice.zones import ZoneInfo


class DepartmentInfo(BaseModel):
    category: str
    agency_code: str
    agency_name: str
    department: str
    helpline: str
    portal: str
    sla_hours: int
    # Set for city-corporation work once the place is known (see zones.py).
    zone: Optional[str] = None
    ward_no: Optional[int] = None
    ward_name: Optional[str] = None


BENGALURU_DEPARTMENTS: dict[str, DepartmentInfo] = {
    "water_leak": DepartmentInfo(
        category="water_leak",
        agency_code="BWSSB",
        agency_name="Bangalore Water Supply and Sewerage Board (BWSSB)",
        department="Water Supply & Pipeline Maintenance",
        helpline="1916",
        portal="bwssb.karnataka.gov.in",
        sla_hours=24,
    ),
    "sewage": DepartmentInfo(
        category="sewage",
        agency_code="BWSSB",
        agency_name="Bangalore Water Supply and Sewerage Board (BWSSB)",
        department="Underground Drainage (UGD) & Sewerage",
        helpline="1916",
        portal="bwssb.karnataka.gov.in",
        sla_hours=24,
    ),
    "pothole": DepartmentInfo(
        category="pothole",
        agency_code="GBA_ROADS",
        agency_name="Greater Bengaluru Authority (GBA) / City Corporation",
        department="Road Infrastructure & Engineering",
        helpline="1533",
        portal="nammabengaluru.org.in",
        sla_hours=72,
    ),
    "garbage": DepartmentInfo(
        category="garbage",
        agency_code="BSWML",
        agency_name="Bengaluru Solid Waste Management Ltd (BSWML) / GBA",
        department="Solid Waste Management",
        helpline="1533",
        portal="nammabengaluru.org.in",
        sla_hours=24,
    ),
    "streetlight": DepartmentInfo(
        category="streetlight",
        agency_code="GBA_ELEC",
        agency_name="Greater Bengaluru Authority (GBA) / City Corporation",
        department="Electrical & Street Lighting",
        helpline="1533",
        portal="nammabengaluru.org.in",
        sla_hours=48,
    ),
    "power_outage": DepartmentInfo(
        category="power_outage",
        agency_code="BESCOM",
        agency_name="Bangalore Electricity Supply Company (BESCOM)",
        department="Power Distribution & Fault Repair",
        helpline="1912",
        portal="bescom.karnataka.gov.in",
        sla_hours=6,
    ),
    "drainage": DepartmentInfo(
        category="drainage",
        agency_code="GBA_SWD",
        agency_name="Greater Bengaluru Authority (GBA) / City Corporation",
        department="Storm Water Drains (SWD)",
        helpline="1533",
        portal="nammabengaluru.org.in",
        sla_hours=48,
    ),
    "traffic_signal": DepartmentInfo(
        category="traffic_signal",
        agency_code="BTP",
        agency_name="Bengaluru Traffic Police (BTP)",
        department="Traffic Management Centre",
        helpline="112",
        portal="btp.gov.in",
        sla_hours=12,
    ),
}

DEFAULT_DEPARTMENT = DepartmentInfo(
    category="general",
    agency_code="GBA_HELPDESK",
    agency_name="Greater Bengaluru Authority (GBA) Sahaaya",
    department="Central Civic Grievance Cell",
    helpline="1533",
    portal="nammabengaluru.org.in",
    sla_hours=72,
)


def is_zoned(agency_code: str) -> bool:
    """City-corporation work: roads, streetlights, drains (GBA) and garbage (BSWML)."""
    return agency_code.startswith("GBA") or agency_code == "BSWML"


def lookup_department(category: str | None, zone: Optional[ZoneInfo] = None) -> DepartmentInfo:
    """Department for a category. City-corporation (GBA) work is narrowed to the zone's corporation."""
    if not category:
        base = DEFAULT_DEPARTMENT
    else:
        base = BENGALURU_DEPARTMENTS.get(category.strip().lower(), DEFAULT_DEPARTMENT)
    if zone and is_zoned(base.agency_code):
        return base.model_copy(
            update={
                "agency_name": f"{zone.name} (GBA)",
                "zone": zone.short,
                "ward_no": zone.ward_no,
                "ward_name": zone.ward_name,
            }
        )
    return base
