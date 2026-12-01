"""Demo data for ParcelWay: a 12-branch network, staff, drivers, customers, 5 weeks of shipments, a live day with manifests and routes."""

from __future__ import annotations

import os
import random
from datetime import datetime, timedelta
from typing import Any

from data.database import Database
from data.seed_catalog import (BRANCHES, CLAIM_TEXT, CUSTOMERS, DRIVERS, EXTRA_CITIES, FAIL_NOTES, GOODS, HOLIDAYS, MESSAGES, PROMOS, RATES, RECIPIENTS, SERVICES, STAFF, STREETS)
from logic import core
from logic.hub import ParcelWayHub


def seed(path: str) -> None:
    if os.path.exists(path):
        os.remove(path)
    db = Database(path)
    db.init_schema()
    db.connect().execute("PRAGMA synchronous = OFF")
    rnd = random.Random(16)
    now = core.now()
    ts = core.stamp
    for k, v in (("company", "ParcelWay Express"), ("phone", "+20 2 5555 0160"), ("support_email", "support@parcelway.example")):
        db.run("INSERT INTO settings (key, value) VALUES (?, ?)", [k, v])
    bid: dict[str, int] = {}
    city_region: dict[str, str] = {}
    for code, name, city, region, kind, lat, lon in BRANCHES:
        bid[code] = db.insert("branches", {"code": code, "name": name, "city": city, "region": region, "kind": kind, "lat": lat, "lon": lon, "pickup_slot_capacity": 8 if kind == "hub" else 5})
        city_region[city] = region
    for c, r in EXTRA_CITIES:
        city_region[c] = r
    for code, name, sla, cutoff, mult, note in SERVICES:
        sid = db.insert("service_levels", {"code": code, "name": name, "sla_days": sla, "cutoff_hour": cutoff, "multiplier": mult, "note": note})
        for zone, (base, per) in RATES.items():
            db.insert("rate_cards", {"service_id": sid, "zone": zone, "base": base, "per_half_kg": per})
    for d, n in HOLIDAYS:
        db.run("INSERT INTO holidays (on_date, name) VALUES (?, ?)", [d, n])
    for code, pct, until, uses in PROMOS:
        db.run("INSERT INTO promo_codes (code, percent, valid_until, uses_left) VALUES (?, ?, ?, ?)", [code, pct, until, uses])

    staff_ids: dict[str, int] = {}
    for n, role, title, color, bc in STAFF:
        staff_ids[n] = db.insert("users", {"name": n, "role": role, "title": title, "color": color, "email": n.split()[0].lower() + "@parcelway.example", "phone": "+20 100 %07d" % rnd.randint(1000000, 9999999), "branch_id": bid[bc], "created": ts()})
    admin, hub_cai = staff_ids["Mariam Fouad"], staff_ids["Tamer Saad"]
    drivers: list[dict[str, Any]] = []
    plate_n = 1000
    for n, bc, vk in DRIVERS:
        plate_n += rnd.randint(11, 97)
        vid = db.insert("vehicles", {"plate": "%s %d" % (rnd.choice(["CAI", "ALX", "GZA", "DKH"]), plate_n), "kind": vk, "capacity_kg": {"bike": 60.0, "van": 900.0, "truck": 5000.0}[vk], "branch_id": bid[bc]})
        uid = db.insert("users", {"name": n, "role": "driver", "title": "Driver, " + vk, "color": "#E2F813", "email": n.split()[0].lower() + "@parcelway.example", "phone": "+20 111 %07d" % rnd.randint(1000000, 9999999), "branch_id": bid[bc], "vehicle_id": vid, "created": ts()})
        drivers.append({"id": uid, "branch": bid[bc], "bc": bc})
    for bc in ("CAI", "ALX"):
        db.insert("vehicles", {"plate": "TRK %d" % rnd.randint(1000, 9999), "kind": "truck", "capacity_kg": 5000.0, "branch_id": bid[bc]})
    db.insert("vehicles", {"plate": "TRK %d" % rnd.randint(1000, 9999), "kind": "truck", "capacity_kg": 5000.0, "branch_id": bid["AST"]})
    custs: list[dict[str, Any]] = []
    colors = ["#D40511", "#B8860B", "#C2410C", "#7A1B8C", "#0F766E", "#1D4ED8"]
    for i, (n, comp, acc, lim, city) in enumerate(CUSTOMERS):
        uid = db.insert("users", {"name": n, "role": "customer", "title": comp or "Individual", "color": colors[i % len(colors)], "email": n.split()[0].lower() + "@example.com", "phone": "+20 122 %07d" % rnd.randint(1000000, 9999999),
                                  "company": comp, "account_type": acc, "credit_limit": 10**9 if acc == "account" else 0, "created": ts()})
        custs.append({"id": uid, "city": city, "acc": acc, "limit": lim, "name": n, "company": comp})
        for j in range(3):
            c2 = rnd.choice(list(city_region))
            db.insert("addresses", {"owner_id": uid, "label": ["Home", "Shop", "Warehouse"][j], "name": n if j == 0 else rnd.choice(RECIPIENTS), "phone": "+20 100 %07d" % rnd.randint(1000000, 9999999),
                                    "street": rnd.choice(STREETS), "city": city if j == 0 else c2, "region": city_region[city if j == 0 else c2], "note": ""})
    hub = ParcelWayHub(db)

    def mk(customer: dict[str, Any], to_city: str | None = None, from_city: str | None = None, service: str | None = None, cod: bool | None = None, good: int | None = None, actor: int = admin) -> dict[str, Any]:
        fc = from_city or customer["city"]
        tc = to_city or rnd.choice([c for c in city_region if c != fc] + [fc] * 2)
        g = GOODS[good if good is not None else rnd.randrange(len(GOODS))]
        l, w, h = g[3]
        pieces = 1 if rnd.random() < 0.8 else 2
        parcels = [{"l": l, "w": w, "h": h, "kg": g[2]} for _ in range(pieces)]
        opts = hub.quote({"from_city": fc, "from_region": city_region[fc], "to_city": tc, "to_region": city_region[tc], "parcels": parcels, "declared": g[4], "cod": 0, "category": g[0]})["options"]
        codes = [o["code"] for o in opts]
        want = service if service in codes else rnd.choice([c for c in codes if c != "same_day"] or codes)
        opt = next(o for o in opts if o["code"] == want)
        use_cod = (rnd.random() < 0.4) if cod is None else cod
        amount = float(rnd.choice([250, 350, 480, 650, 900, 1250, 1800])) if use_cod and g[4] > 0 else 0.0
        sv = db.row("SELECT id FROM service_levels WHERE code = ?", [want])
        assert sv is not None
        return hub.create_shipment(actor, {"customer": customer["id"], "service": sv["id"], "sender_name": customer["company"] or customer["name"], "sender_phone": "+20 122 5550101", "sender_street": rnd.choice(STREETS), "sender_city": fc, "sender_region": city_region[fc],
                                           "recipient_name": rnd.choice(RECIPIENTS), "recipient_phone": "+20 100 %07d" % rnd.randint(1000000, 9999999), "recipient_street": rnd.choice(STREETS), "recipient_city": tc, "recipient_region": city_region[tc],
                                           "parcels": parcels, "category": g[0], "description": g[1], "declared": g[4], "cod": amount, "fragile": 1 if g[0] in ("electronics", "gifts") and rnd.random() < 0.5 else 0, "promo": "WELCOME10" if rnd.random() < 0.08 else ""}) | {"opt": opt["code"]}

    def drivers_of(branch_id: int) -> list[dict[str, Any]]:
        return [d for d in drivers if d["branch"] == branch_id] or drivers

    # ------------------------------------------------------------ history (backdated)
    def retime(sid: int, created: datetime, final: str, fails: int = 0) -> None:
        s = hub.shipment(sid)
        sv = db.row("SELECT * FROM service_levels WHERE id = ?", [s["service_id"]])
        assert sv is not None
        eta = core.eta_for(created, sv["sla_days"], sv["cutoff_hour"], hub.holidays())
        same = s["origin_branch_id"] == s["dest_branch_id"]
        db.run("DELETE FROM tracking_events WHERE shipment_id = ?", [sid])
        t = created
        cap = now - timedelta(minutes=5)

        def ev(status: str, place: int, detail: str = "", actor: int | None = None, title: str = "") -> None:
            nonlocal t
            at = min(t, cap)
            b = db.row("SELECT lat, lon FROM branches WHERE id = ?", [place])
            db.insert("tracking_events", {"shipment_id": sid, "at": ts(at), "status": status, "title": title or core.STAGE_TITLES[status], "detail": detail, "branch_id": place, "actor_id": actor, "lat": b["lat"] if b else None, "lon": b["lon"] if b else None})

        ev("created", s["origin_branch_id"], "Booked online")
        order = ["picked_up", "at_origin_hub"] + ([] if same else ["in_transit", "at_dest_hub"]) + ["out_for_delivery"]
        attempts = 0
        drv = rnd.choice(drivers_of(s["dest_branch_id"]))["id"]
        status = "created"
        delivered_at = None
        signed = ""
        stop_at = {"created": -1, "picked_up": 0, "at_origin_hub": 1, "in_transit": 2, "at_dest_hub": 3, "out_for_delivery": 99}
        if final in ("cancelled", "on_hold"):
            if final == "cancelled":
                t += timedelta(hours=2)
                ev("cancelled", s["origin_branch_id"], "Cancelled before pickup")
                status = "cancelled"
            else:
                for st in order[:2]:
                    t += timedelta(hours=rnd.randint(2, 6))
                    ev(st, s["origin_branch_id"] if st != "in_transit" else s["origin_branch_id"])
                t += timedelta(hours=3)
                ev("on_hold", s["origin_branch_id"], "Customs paper missing, waiting for sender")
                status = "on_hold"
        else:
            limit = len(order) if final in ("delivered", "failed_attempt", "returned", "out_for_delivery") else stop_at.get(final, 0) + 1
            for k, st in enumerate(order[:limit]):
                t += timedelta(hours=rnd.randint(3, 9) if st != "out_for_delivery" else rnd.randint(14, 20))
                place = s["origin_branch_id"] if st in ("picked_up", "at_origin_hub", "in_transit") else s["dest_branch_id"]
                if st == "out_for_delivery" and not hub.holidays() is None:
                    while not core.working_day(t.date(), hub.holidays()):
                        t += timedelta(days=1)
                    t = t.replace(hour=rnd.randint(8, 10), minute=rnd.randint(0, 59))
                ev(st, place, "" if st != "in_transit" else "Linehaul to " + str(db.value("SELECT name FROM branches WHERE id = ?", [s["dest_branch_id"]], "")))
                status = st
            if final in ("delivered", "failed_attempt", "returned"):
                nfail = fails if final == "delivered" else (3 if final == "returned" else max(1, fails))
                for n in range(1, nfail + 1):
                    t += timedelta(hours=rnd.randint(3, 7))
                    reason = rnd.choice(core.FAIL_REASONS)
                    attempts += 1
                    db.insert("delivery_attempts", {"shipment_id": sid, "driver_id": drv, "at": ts(min(t, cap)), "number": attempts, "outcome": "failed", "reason": reason, "note": rnd.choice(FAIL_NOTES)})
                    ev("failed_attempt", s["dest_branch_id"], f"Attempt {attempts} of 3: {reason}", drv)
                    status = "failed_attempt"
                    if final == "returned" and n == 3:
                        break
                    if final == "failed_attempt" and n == nfail:
                        break
                    t += timedelta(days=1)
                    while not core.working_day(t.date(), hub.holidays()):
                        t += timedelta(days=1)
                    t = t.replace(hour=rnd.randint(8, 10))
                    ev("out_for_delivery", s["dest_branch_id"], "", drv)
                    status = "out_for_delivery"
                if final == "delivered":
                    t += timedelta(hours=rnd.randint(2, 6))
                    attempts += 1
                    signed = s["recipient_name"] if rnd.random() < 0.8 else rnd.choice(["Doorman", "Neighbour", "Family member"])
                    delivered_at = ts(min(t, cap))
                    db.insert("delivery_attempts", {"shipment_id": sid, "driver_id": drv, "at": delivered_at, "number": attempts, "outcome": "delivered", "receiver": signed, "otp_used": 1, "cod_collected": s["cod_amount"]})
                    ev("delivered", s["dest_branch_id"], "Signed by " + signed, drv)
                    status = "delivered"
                    if s["cod_amount"] > 0:
                        db.insert("cod_collections", {"shipment_id": sid, "driver_id": drv, "amount": s["cod_amount"], "collected_at": delivered_at})
        last = db.value("SELECT MAX(at) FROM tracking_events WHERE shipment_id = ?", [sid], ts(created))
        db.update("shipments", sid, {"created": ts(created), "eta": eta.isoformat(), "status": "returned" if final == "returned" else status, "attempts": attempts, "delivered_at": delivered_at, "signed_by": signed, "last_scan": last,
                                     "late": 1 if core.is_late(eta.isoformat(), status) else 0, "hold_reason": "Customs paper missing, waiting for sender" if status == "on_hold" else ""})
        if final == "returned":
            hub.db.update("shipments", sid, {"status": "returned"})
        if final == "failed_attempt" or status == "on_hold":
            hub.open_exception(sid, "failed" if final == "failed_attempt" else "stuck", "Needs a call to the recipient" if final == "failed_attempt" else "Waiting for sender")

    finals = ["delivered"] * 66 + ["failed_attempt"] * 3 + ["returned"] * 3 + ["cancelled"] * 3 + ["on_hold"] * 2 + ["in_transit"] * 5 + ["at_dest_hub"] * 4 + ["at_origin_hub"] * 3 + ["out_for_delivery"] * 4 + ["picked_up"] * 3
    rnd.shuffle(finals)
    for i, final in enumerate(finals):
        days_ago = rnd.choice([0, 1, 1, 2, 2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 21, 25, 30, 33, 36, 38, 40, 42, 44, 46, 48, 50]) if final == "delivered" else (rnd.randint(0, 3) if final in ("in_transit", "at_dest_hub", "at_origin_hub", "out_for_delivery", "picked_up") else rnd.randint(2, 20))
        if final == "returned":
            days_ago = max(days_ago, 8)
        created = now - timedelta(days=days_ago, hours=rnd.randint(1, 10))
        if final in ("in_transit", "at_dest_hub", "at_origin_hub", "out_for_delivery", "picked_up") and days_ago == 0:
            created = now - timedelta(hours=rnd.randint(8, 20))
        cu = rnd.choice(custs)
        r = mk(cu)
        retime(r["id"], created, final, fails=1 if (final == "delivered" and rnd.random() < 0.15) else 0)
        if final == "returned":
            db.update("shipments", r["id"], {"status": "failed_attempt"})
            hub._make_return(hub_cai, hub.shipment(r["id"]), "Three failed attempts")
    # a few late active parcels
    for s in db.rows("SELECT id FROM shipments WHERE status IN ('in_transit','at_origin_hub') ORDER BY id LIMIT 3"):
        db.update("shipments", s["id"], {"eta": (core.today() - timedelta(days=2)).isoformat()})
    # cash handed in for old days
    by: dict[tuple[int, str], list[dict[str, Any]]] = {}
    for c in db.rows("SELECT * FROM cod_collections ORDER BY collected_at"):
        by.setdefault((c["driver_id"], c["collected_at"][:10]), []).append(c)
    for (drv, day), rows in sorted(by.items()):
        age = (core.today() - core.pday(day)).days
        if age == 0:
            continue
        status = "paid_out" if age > 7 else ("verified" if age > 1 else "handed")
        rid = db.insert("remittances", {"driver_id": drv, "created": day + " 18:30:00", "total": core.money(sum(x["amount"] for x in rows)), "items": len(rows), "status": status, "verified_by": hub_cai if status != "handed" else None})
        for x in rows:
            db.update("cod_collections", x["id"], {"remittance_id": rid})

    # ------------------------------------------------------------ live day: pickups, manifests, routes
    nxt = core.today() + timedelta(days=1)
    hol = hub.holidays()
    nxt = core.next_working(nxt, hol)
    live: dict[str, list[int]] = {k: [] for k in ("A", "B", "C", "D", "E", "F")}
    big = [c for c in custs if c["acc"] == "account"]
    for i in range(6):  # waiting for pickup
        cu = big[i % len(big)]
        r = mk(cu, to_city=rnd.choice(["Alexandria", "Cairo", "Assiut", "Mansoura"]), from_city="Cairo" if cu["city"] in ("Cairo", "Giza", "Nasr City", "Maadi", "Heliopolis") else cu["city"])
        live["A"].append(r["id"])
    for cu in big[:4]:
        s = hub.my_shipments(cu["id"], "created")
        ids = [x["id"] for x in s if x["status"] == "created"][:3]
        if ids:
            sh = hub.shipment(ids[0])
            try:
                hub.request_pickup(cu["id"], nxt.isoformat(), rnd.choice(core.SLOTS), sh["sender_street"], sh["sender_city"], sh["sender_region"], len(ids), "Please call at the gate.", None, ids)
            except Exception:
                pass
    for i in range(14):  # at Cairo hub, ready to leave
        cu = rnd.choice(custs[:4] + custs[6:7])
        r = mk(cu, to_city=rnd.choice(["Alexandria", "Alexandria", "Assiut", "Luxor"]), from_city="Cairo", service="express")
        hub.step(r["id"], "picked_up", "", bid["CAI"], hub_cai)
        hub.step(r["id"], "at_origin_hub", "", bid["CAI"], hub_cai)
        live["B"].append(r["id"])
    alx = [x for x in live["B"] if hub.shipment(x)["dest_branch_id"] == bid["ALX"]]
    ast = [x for x in live["B"] if hub.shipment(x)["dest_branch_id"] == bid["AST"]]
    lxr = [x for x in live["B"] if hub.shipment(x)["dest_branch_id"] == bid["LXR"]]
    truck = db.value("SELECT id FROM vehicles WHERE kind = 'truck' AND branch_id = ?", [bid["CAI"]], 0) or None
    m1 = hub.create_manifest(hub_cai, bid["CAI"], bid["ALX"], truck)
    for sid in alx[:3]:
        hub.manifest_add(hub_cai, m1, hub.shipment(sid)["waybill"])
    if len(alx) > 5:
        m2 = hub.create_manifest(hub_cai, bid["CAI"], bid["ALX"], truck)
        for sid in alx[3:6]:
            hub.manifest_add(hub_cai, m2, hub.shipment(sid)["waybill"])
        hub.manifest_seal(hub_cai, m2)
    if ast:
        m3 = hub.create_manifest(hub_cai, bid["CAI"], bid["AST"], truck)
        for sid in ast[:4]:
            hub.manifest_add(hub_cai, m3, hub.shipment(sid)["waybill"])
        hub.manifest_seal(hub_cai, m3)
        hub.manifest_depart(hub_cai, m3)
    # a lane arrived into Cairo from Alexandria, same-city parcels at Cairo, then Cairo routes
    arrived: list[int] = []
    for i in range(10):
        cu = rnd.choice(custs[4:6] + custs[0:1])
        r = mk(cu, to_city="Cairo", from_city="Alexandria", service="express")
        hub.step(r["id"], "picked_up", "", bid["ALX"], staff_ids["Dalia Wagdy"])
        hub.step(r["id"], "at_origin_hub", "", bid["ALX"], staff_ids["Dalia Wagdy"])
        arrived.append(r["id"])
    m4 = hub.create_manifest(staff_ids["Dalia Wagdy"], bid["ALX"], bid["CAI"], None)
    for sid in arrived:
        hub.manifest_add(staff_ids["Dalia Wagdy"], m4, hub.shipment(sid)["waybill"])
    hub.manifest_seal(staff_ids["Dalia Wagdy"], m4)
    hub.manifest_depart(staff_ids["Dalia Wagdy"], m4)
    hub.manifest_arrive(hub_cai, m4)
    local = []
    for i in range(10):
        cu = rnd.choice(custs[:4])
        r = mk(cu, to_city="Cairo", from_city="Cairo", service=rnd.choice(["standard", "express"]))
        hub.step(r["id"], "picked_up", "", bid["CAI"], hub_cai)
        hub.step(r["id"], "at_origin_hub", "", bid["CAI"], hub_cai)
        local.append(r["id"])
    cairo_drivers = [d for d in drivers if d["branch"] == bid["CAI"]]
    r1 = hub.create_route(hub_cai, cairo_drivers[0]["id"], core.today().isoformat())
    r2 = hub.create_route(hub_cai, cairo_drivers[1]["id"], core.today().isoformat())
    for i, sid in enumerate(arrived + local):
        hub.route_add(hub_cai, r1 if i % 2 == 0 else r2, hub.shipment(sid)["waybill"])
    hub.start_route(hub_cai, r1)
    stops = db.rows("SELECT shipment_id FROM route_stops WHERE route_id = ? ORDER BY seq", [r1])
    for k, st in enumerate(stops):
        s = hub.shipment(st["shipment_id"])
        if k < 5:
            if s["cod_amount"] > 0:
                hub.deliver(cairo_drivers[0]["id"], s["id"], s["otp"], "", s["cod_amount"])
            else:
                hub.deliver(cairo_drivers[0]["id"], s["id"], s["otp"], "")
        elif k == 5:
            hub.fail_delivery(cairo_drivers[0]["id"], s["id"], "Recipient not available", "Called twice, no answer")
    # tomorrow's planned route in Alexandria
    r3 = hub.create_route(staff_ids["Dalia Wagdy"], [d for d in drivers if d["bc"] == "ALX"][0]["id"], nxt.isoformat())
    # one delivered cash handed in today
    drv0 = cairo_drivers[0]["id"]
    if db.value("SELECT COUNT(*) FROM cod_collections WHERE driver_id = ? AND remittance_id IS NULL", [drv0], 0) > 1:
        pass
    # ------------------------------------------------------------ claims, invoices, messages
    delivered = db.rows("SELECT id, eta, delivered_at, customer_id, declared_value, price_total FROM shipments WHERE status = 'delivered' AND delivered_at >= ? ORDER BY id DESC", [ts(now - timedelta(days=12))])
    made = []
    for s in delivered:
        if len(made) >= 4:
            break
        db.update("shipments", s["id"], {"eta": (core.pday(s["delivered_at"]) - timedelta(days=3)).isoformat()}) if len(made) == 0 else None
        kind = "delay" if len(made) == 0 else "damaged"
        amount = s["price_total"] if kind == "delay" else max(100.0, min(s["declared_value"], 600.0))
        if kind == "damaged" and s["declared_value"] <= 0:
            continue
        try:
            made.append(hub.open_claim(s["customer_id"], s["id"], kind, amount, CLAIM_TEXT[kind]))
        except Exception:
            continue
    lost = db.row("SELECT id, customer_id, declared_value FROM shipments WHERE status = 'in_transit' AND declared_value > 0 LIMIT 1")
    if lost:
        old = ts(now - timedelta(days=7))
        db.update("shipments", lost["id"], {"last_scan": old})
        db.run("UPDATE tracking_events SET at = ? WHERE shipment_id = ?", [old, lost["id"]])
        try:
            made.append(hub.open_claim(lost["customer_id"], lost["id"], "lost", min(lost["declared_value"], 900.0), CLAIM_TEXT["lost"]))
        except Exception:
            pass
    plan = ["investigating", "approved", "paid", "rejected"]
    for cid, dec in zip(made[1:], plan):
        try:
            if dec == "investigating":
                hub.decide_claim(hub_cai, cid, "investigating", "Checking the scans.")
            elif dec == "approved":
                hub.decide_claim(admin, cid, "approved", "Photos confirm the damage.")
            elif dec == "paid":
                hub.decide_claim(admin, cid, "approved", "Verified with the driver.")
                hub.decide_claim(admin, cid, "paid", "Paid to the account.")
            else:
                hub.decide_claim(admin, cid, "rejected", "Packaging was not suitable for fragile goods.")
        except Exception:
            pass
    prev = (core.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    hub.generate_invoices(admin, prev)
    invs = db.rows("SELECT id FROM invoices WHERE kind = 'monthly' ORDER BY id")
    for i, inv in enumerate(invs):
        if i % 2 == 0:
            hub.pay_invoice(admin, inv["id"], rnd.choice(["Bank transfer", "Card"]))
    for cu in custs:
        if cu["acc"] == "account":
            db.update("users", cu["id"], {"credit_limit": float(next(c[3] for c in CUSTOMERS if c[0] == cu["name"]))})
    for i, cu in enumerate(custs[:6]):
        hub.send_message(cu["id"], MESSAGES[i % 4])
        hub.send_message(hub_cai, "Thank you for writing. We checked your shipment and the driver will call you.", cu["id"])
    db.run("DELETE FROM notifications")
    for cu in custs[:8]:
        hub.notify(cu["id"], "Shipment update", "One of your parcels is out for delivery", "c/shipments")
    for h in (hub_cai, admin):
        hub.notify(h, "Exceptions need attention", "Open exceptions in the network", "h/exceptions")
    hub.refresh_flags()
    db.close()
