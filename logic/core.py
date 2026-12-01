"""Pure business rules of ParcelWay (no database here, so they are easy to test).

Rules T1-T20 live next to the code that enforces them:
  T1  a waybill is "PW" + 9 digits + 1 check digit (the 9 digits modulo 7); a scan or search with a wrong check digit is refused
  T2  volumetric weight = L x W x H / 5000 per piece; the chargeable weight is the larger of actual and volumetric, rounded up to 0.5 kg
  T3  zone: 1 same city, 2 same region, 3 neighbouring regions, 4 far regions; price = base + extra half kilos x per-half-kilo, times the service multiplier
  T4  service levels have an SLA in working days (Friday and holidays do not count); after the cut-off hour the clock starts the next working day
  T5  surcharges: fuel 8%, remote city +25, COD fee 2% (min 10), insurance 1% of the declared value above 1,000, address change 15; tax 14%; a promo code takes a percent off the base price
  T6  limits: 30 kg per shipment, 120 cm longest side, declared value up to 50,000, COD up to 20,000, no prohibited category
  T7  status flow: created > picked_up > at_origin_hub > in_transit > at_dest_hub > out_for_delivery > delivered; a failed attempt returns to out_for_delivery or ends in returned; on_hold and cancelled are side exits
  T8  every scan must follow the flow (no jumping) and writes a tracking event with the place and the person
  T9  a pickup is booked for a future working day in a slot (09-12, 12-15, 15-18); a branch takes at most 6 per slot; it can be cancelled until it is collected
  T10 a linehaul manifest carries parcels that sit at its origin hub and are bound for its destination; a sealed manifest is locked; the arrival scan moves every parcel
  T11 a route holds at most 40 stops and at most the vehicle capacity in kg; a parcel is on one open route only
  T12 a delivery attempt that fails needs a reason; the third failed attempt sends the parcel back to the sender
  T13 delivery needs proof: the 4-digit code the recipient got, or a receiver name for parcels with no COD
  T14 COD: the driver collects exactly the COD amount; collections are handed in as one remittance, verified by the hub, and paid out to the sender minus the COD fee
  T15 a shipment can be cancelled until it is picked up; the price is refunded
  T16 a claim: lost after 5 days without a scan, damaged within 14 days of delivery, delay 2 or more days after the ETA; one claim per shipment, amount up to the declared value (delay: up to the shipping price)
  T17 an account customer is billed monthly; a paid invoice is locked; new shipments stop when the unpaid total passes the credit limit
  T18 a shipment is flagged late when it is past its ETA and not delivered; a late flag opens an exception for the hub
  T19 a return to sender creates a new shipment (waybill linked to the first) that costs half of the original delivery price
  T20 the delivery address can change until the parcel is out for delivery; it can move the parcel to another destination branch and costs the address change fee
"""

from __future__ import annotations

import math
from datetime import date, datetime, timedelta

TAX_RATE = 0.14
FUEL_RATE = 0.08
COD_RATE = 0.02
COD_MIN = 10.0
INSURANCE_FREE = 1000.0
INSURANCE_RATE = 0.01
REMOTE_FEE = 25.0
ADDRESS_FEE = 15.0
MAX_KG = 30.0
MAX_SIDE = 120.0
MAX_VALUE = 50000.0
MAX_COD = 20000.0
MAX_ATTEMPTS = 3
ROUTE_STOPS = 40
SLOT_LIMIT = 6
SLOTS = ["09-12", "12-15", "15-18"]
LOST_DAYS = 5
DAMAGE_DAYS = 14
DELAY_DAYS = 2
PROHIBITED = ["weapons", "explosives", "drugs", "live animals", "cash"]
CATEGORIES = ["general", "documents", "electronics", "clothing", "cosmetics", "books", "food", "spare parts", "gifts", "medical"]
REGIONS = ["Greater Cairo", "Alexandria", "Delta", "Canal", "Upper Egypt", "Red Sea"]
# region distance classes: 0 same, 1 neighbour, 2 far
_NEAR = {("Greater Cairo", "Delta"), ("Greater Cairo", "Canal"), ("Greater Cairo", "Alexandria"), ("Delta", "Alexandria"), ("Delta", "Canal"),
         ("Greater Cairo", "Upper Egypt"), ("Canal", "Red Sea")}
REMOTE_CITIES = {"Aswan", "Luxor", "Marsa Alam", "Hurghada", "Siwa", "Sharm El Sheikh"}
FLOW = {
    "created": ["picked_up", "cancelled", "on_hold"],
    "picked_up": ["at_origin_hub", "on_hold"],
    "at_origin_hub": ["in_transit", "out_for_delivery", "on_hold"],
    "in_transit": ["at_dest_hub", "on_hold"],
    "at_dest_hub": ["out_for_delivery", "on_hold"],
    "out_for_delivery": ["delivered", "failed_attempt", "at_dest_hub", "on_hold"],
    "failed_attempt": ["out_for_delivery", "returned", "on_hold"],
    "on_hold": ["at_origin_hub", "at_dest_hub", "out_for_delivery", "returned"],
    "delivered": [],
    "returned": [],
    "cancelled": [],
}
ACTIVE = ["created", "picked_up", "at_origin_hub", "in_transit", "at_dest_hub", "out_for_delivery", "failed_attempt", "on_hold"]
STAGE_TITLES = {
    "created": "Shipment created",
    "picked_up": "Picked up from sender",
    "at_origin_hub": "Arrived at origin facility",
    "in_transit": "Departed, in transit",
    "at_dest_hub": "Arrived at destination facility",
    "out_for_delivery": "Out for delivery",
    "delivered": "Delivered",
    "failed_attempt": "Delivery attempt failed",
    "returned": "Returned to sender",
    "on_hold": "On hold",
    "cancelled": "Cancelled",
}
FAIL_REASONS = ["Recipient not available", "Wrong address", "Refused by recipient", "Phone not answering", "Business closed", "Reschedule requested"]


def now() -> datetime:
    return datetime.now()


def stamp(dt: datetime | None = None) -> str:
    return (dt or now()).strftime("%Y-%m-%d %H:%M:%S")


def today() -> date:
    return date.today()


def parse(text: str) -> datetime:
    t = str(text)
    if len(t) > 16:
        return datetime.strptime(t[:19], "%Y-%m-%d %H:%M:%S")
    if len(t) > 10:
        return datetime.strptime(t[:16], "%Y-%m-%d %H:%M")
    return datetime.strptime(t[:10], "%Y-%m-%d")


def pday(text: str) -> date:
    return datetime.strptime(str(text)[:10], "%Y-%m-%d").date()


def money(x: float) -> float:
    return round(x + 1e-9, 2)


# ---------------------------------------------------------------- T1 waybill
def check_digit(n: int) -> int:
    return n % 7


def make_waybill(n: int) -> str:
    return "PW%09d%d" % (n, check_digit(n))


def valid_waybill(code: str) -> bool:
    c = str(code).strip().upper()
    if len(c) != 12 or not c.startswith("PW") or not c[2:].isdigit():
        return False
    return int(c[2:11]) % 7 == int(c[11])


def norm_waybill(code: str) -> str:
    return str(code).strip().upper().replace(" ", "").replace("-", "")


# ---------------------------------------------------------------- T2 weight
def volumetric(length: float, width: float, height: float) -> float:
    return round(length * width * height / 5000.0, 2)


def chargeable(actual: float, vol: float) -> float:
    kg = max(actual, vol, 0.5)
    return math.ceil(kg * 2 - 1e-9) / 2


# ---------------------------------------------------------------- T3 zone and price
def zone_of(city_a: str, region_a: str, city_b: str, region_b: str) -> int:
    if city_a.strip().lower() == city_b.strip().lower():
        return 1
    if region_a == region_b:
        return 2
    if (region_a, region_b) in _NEAR or (region_b, region_a) in _NEAR:
        return 3
    return 4


def is_remote(city: str) -> bool:
    return city in REMOTE_CITIES


def base_price(base: float, per_half: float, kg: float, multiplier: float = 1.0) -> float:
    extra = max(0, math.ceil((kg - 0.5) * 2 - 1e-9))
    return money((base + extra * per_half) * multiplier)


# ---------------------------------------------------------------- T5 surcharges
def cod_fee(cod: float) -> float:
    if cod <= 0:
        return 0.0
    return money(max(COD_MIN, cod * COD_RATE))


def insurance_fee(declared: float) -> float:
    return money(max(0.0, declared - INSURANCE_FREE) * INSURANCE_RATE)


def quote(base: float, per_half: float, kg: float, multiplier: float, remote: bool, cod: float, declared: float, promo_percent: float = 0.0, fragile: bool = False) -> dict[str, float]:
    b = base_price(base, per_half, kg, multiplier)
    discount = money(b * promo_percent / 100.0)
    net = b - discount
    fuel = money(net * FUEL_RATE)
    extras = money((REMOTE_FEE if remote else 0.0) + cod_fee(cod) + insurance_fee(declared) + (10.0 if fragile else 0.0))
    sub = money(net + fuel + extras)
    tax = money(sub * TAX_RATE)
    return {"base": b, "discount": discount, "fuel": fuel, "extras": extras, "tax": tax, "total": money(sub + tax)}


# ---------------------------------------------------------------- T4 eta
def working_day(d: date, holidays: set[str]) -> bool:
    return d.weekday() != 4 and d.isoformat() not in holidays


def next_working(d: date, holidays: set[str]) -> date:
    while not working_day(d, holidays):
        d += timedelta(days=1)
    return d


def add_working_days(start: date, days: int, holidays: set[str]) -> date:
    d = next_working(start, holidays)
    left = days
    while left > 0:
        d += timedelta(days=1)
        if working_day(d, holidays):
            left -= 1
    return d


def eta_for(created: datetime, sla_days: int, cutoff_hour: int, holidays: set[str]) -> date:
    start = created.date()
    if created.hour >= cutoff_hour or not working_day(start, holidays):
        start += timedelta(days=1)
    return add_working_days(start, sla_days, holidays)


# ---------------------------------------------------------------- T6 limits
def limit_problems(kg: float, longest: float, declared: float, cod: float, category: str, description: str) -> list[str]:
    out = []
    if kg > MAX_KG:
        out.append("Over the 30 kg limit.")
    if longest > MAX_SIDE:
        out.append("Longest side is over 120 cm.")
    if declared > MAX_VALUE:
        out.append("Declared value is over 50,000.")
    if cod > MAX_COD:
        out.append("COD amount is over 20,000.")
    text = (category + " " + description).lower()
    for word in PROHIBITED:
        if word in text:
            out.append("Prohibited item: " + word + ".")
    return out


# ---------------------------------------------------------------- T7 / T8 status
def can_move(current: str, nxt: str) -> bool:
    return nxt in FLOW.get(current, [])


def otp_for(waybill: str) -> str:
    return "%04d" % (sum((i + 3) * ord(c) for i, c in enumerate(waybill)) % 10000)


# ---------------------------------------------------------------- T9 pickup
def pickup_day_ok(day: date, holidays: set[str], ref: date | None = None) -> bool:
    return day >= (ref or today()) and working_day(day, holidays)


# ---------------------------------------------------------------- T16 claims
def claim_window(kind: str, status: str, last_scan: str, delivered_at: str | None, eta: str, ref: datetime | None = None) -> str:
    """Return an empty string when the claim is allowed, else the reason."""
    r = ref or now()
    if kind == "lost":
        if status in ("delivered", "returned", "cancelled"):
            return "A delivered or returned shipment cannot be lost."
        if (r - parse(last_scan)).days < LOST_DAYS:
            return "A shipment counts as lost after 5 days without a scan."
    elif kind == "damaged":
        if status != "delivered" or not delivered_at:
            return "Damage can be claimed after delivery."
        if (r - parse(delivered_at)).days > DAMAGE_DAYS:
            return "The 14 day damage claim window has passed."
    elif kind == "delay":
        end = parse(delivered_at) if delivered_at else r
        if (end.date() - pday(eta)).days < DELAY_DAYS:
            return "A delay claim needs 2 or more days after the ETA."
    return ""


def is_late(eta: str, status: str, ref: datetime | None = None) -> bool:
    """T18."""
    if status in ("delivered", "returned", "cancelled"):
        return False
    return (ref or now()).date() > pday(eta)
