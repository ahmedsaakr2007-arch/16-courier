"""JSON routes of the ParcelWay web app. The signed-in person is passed as ?u=ID."""

from __future__ import annotations

from typing import Any, Callable

from logic.hub import ParcelWayHub

Route = Callable[[dict, dict], Any]


def _int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _f(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def build_routes(hub: ParcelWayHub) -> dict[str, Route]:
    def me(q: dict, b: dict) -> int:
        return _int(q.get("u", b.get("u")), 0)

    def opt(v: Any) -> int | None:
        n = _int(v)
        return n or None

    def signin(q: dict, b: dict) -> Any:

        """The demo account the listing hands out. Nothing changes here."""

        hub.need(str(b.get("user", "")).strip().lower() == "demo" and str(b.get("pass", "")) == "demo1234",

                 "Wrong username or password.")

        return {"ok": True}


    routes: dict[str, Route] = {
        "/api/who": lambda q, b: hub.who(),

        "/api/signin": signin,
        "/api/lookups": lambda q, b: hub.lookups(),
        "/api/search": lambda q, b: hub.search(me(q, b), q.get("q", "")),
        "/api/notifications": lambda q, b: hub.notifications(me(q, b)),
        "/api/notifications/read": lambda q, b: hub.read_all(me(q, b)),
        "/api/public/coverage": lambda q, b: hub.coverage(),
        "/api/track": lambda q, b: hub.track(q.get("code", "")),
        "/api/quote": lambda q, b: hub.quote(b),
        "/api/customer/home": lambda q, b: hub.customer_home(me(q, b)),
        "/api/shipments": lambda q, b: hub.my_shipments(me(q, b), q.get("status", ""), q.get("q", ""), opt(q.get("customer"))),
        "/api/shipment": lambda q, b: hub.shipment_detail(me(q, b), _int(q.get("id"))),
        "/api/shipment/create": lambda q, b: hub.create_shipment(me(q, b), b),
        "/api/shipment/cancel": lambda q, b: hub.cancel_shipment(me(q, b), _int(b.get("id"))),
        "/api/shipment/address": lambda q, b: hub.change_address(me(q, b), _int(b.get("id")), str(b.get("street", "")), str(b.get("city", "")), str(b.get("region", ""))),
        "/api/shipment/watch": lambda q, b: hub.toggle_watch(me(q, b), _int(b.get("id"))),
        "/api/pickups": lambda q, b: hub.my_pickups(me(q, b)),
        "/api/pickup/slots": lambda q, b: hub.slots(q.get("city", ""), q.get("region", ""), q.get("day", "")),
        "/api/pickup/request": lambda q, b: hub.request_pickup(me(q, b), str(b.get("day", "")), str(b.get("slot", "")), str(b.get("street", "")), str(b.get("city", "")), str(b.get("region", "")), _int(b.get("parcels"), 1), str(b.get("note", "")), opt(b.get("customer")), [int(x) for x in b.get("shipments", [])]),
        "/api/pickup/cancel": lambda q, b: hub.cancel_pickup(me(q, b), _int(b.get("id"))),
        "/api/addresses": lambda q, b: hub.addresses(me(q, b), opt(q.get("customer"))),
        "/api/address/save": lambda q, b: hub.save_address(me(q, b), b),
        "/api/address/delete": lambda q, b: hub.delete_address(me(q, b), _int(b.get("id"))),
        "/api/thread": lambda q, b: hub.thread(me(q, b), opt(q.get("customer"))),
        "/api/message": lambda q, b: hub.send_message(me(q, b), str(b.get("body", "")), opt(b.get("customer")), opt(b.get("shipment"))),
        "/api/inbox": lambda q, b: hub.inbox(me(q, b)),
        "/api/invoices": lambda q, b: hub.invoices(me(q, b), q.get("status", ""), opt(q.get("customer"))),
        "/api/invoice": lambda q, b: hub.invoice(me(q, b), _int(q.get("id"))),
        "/api/invoice/pay": lambda q, b: hub.pay_invoice(me(q, b), _int(b.get("id")), str(b.get("method", ""))),
        "/api/invoice/void": lambda q, b: hub.void_invoice(me(q, b), _int(b.get("id"))),
        "/api/claims": lambda q, b: hub.claims(me(q, b), q.get("status", "")),
        "/api/claim/open": lambda q, b: hub.open_claim(me(q, b), _int(b.get("shipment")), str(b.get("kind", "")), _f(b.get("amount")), str(b.get("description", ""))),
        "/api/claim/decide": lambda q, b: hub.decide_claim(me(q, b), _int(b.get("id")), str(b.get("decision", "")), str(b.get("note", "")), _f(b.get("amount"), -1) if b.get("amount") not in (None, "") else None),
        "/api/hub/dashboard": lambda q, b: hub.hub_dashboard(me(q, b)),
        "/api/hub/today": lambda q, b: hub.hub_today(me(q, b)),
        "/api/hub/scan": lambda q, b: hub.scan(me(q, b), str(b.get("code", "")), str(b.get("status", "")), opt(b.get("branch")), str(b.get("note", ""))),
        "/api/hub/release": lambda q, b: hub.release_hold(me(q, b), _int(b.get("id")), str(b.get("note", ""))),
        "/api/hub/return": lambda q, b: hub.return_to_sender(me(q, b), _int(b.get("id")), str(b.get("note", ""))),
        "/api/exceptions": lambda q, b: hub.exceptions(me(q, b), q.get("status", "open") or "open"),
        "/api/exception/resolve": lambda q, b: hub.resolve_exception(me(q, b), _int(b.get("id")), str(b.get("note", ""))),
        "/api/manifests": lambda q, b: hub.manifests(me(q, b), q.get("status", "")),
        "/api/manifest": lambda q, b: hub.manifest(me(q, b), _int(q.get("id"))),
        "/api/manifest/create": lambda q, b: hub.create_manifest(me(q, b), _int(b.get("from")), _int(b.get("to")), opt(b.get("vehicle"))),
        "/api/manifest/add": lambda q, b: hub.manifest_add(me(q, b), _int(b.get("id")), str(b.get("code", ""))),
        "/api/manifest/remove": lambda q, b: hub.manifest_remove(me(q, b), _int(b.get("id")), _int(b.get("shipment"))),
        "/api/manifest/seal": lambda q, b: hub.manifest_seal(me(q, b), _int(b.get("id"))),
        "/api/manifest/depart": lambda q, b: hub.manifest_depart(me(q, b), _int(b.get("id"))),
        "/api/manifest/arrive": lambda q, b: hub.manifest_arrive(me(q, b), _int(b.get("id"))),
        "/api/routes": lambda q, b: hub.routes(me(q, b), q.get("day", "")),
        "/api/route": lambda q, b: hub.route_detail(me(q, b), _int(q.get("id"))),
        "/api/route/create": lambda q, b: hub.create_route(me(q, b), _int(b.get("driver")), str(b.get("day", ""))),
        "/api/route/add": lambda q, b: hub.route_add(me(q, b), _int(b.get("id")), str(b.get("code", "")), opt(b.get("pickup"))),
        "/api/route/remove": lambda q, b: hub.route_remove(me(q, b), _int(b.get("id")), _int(b.get("stop"))),
        "/api/route/auto": lambda q, b: hub.auto_plan(me(q, b), _int(b.get("branch")), str(b.get("day", ""))),
        "/api/network": lambda q, b: hub.network(me(q, b)),
        "/api/cod": lambda q, b: hub.cod_summary(me(q, b)),
        "/api/cod/verify": lambda q, b: hub.verify_remittance(me(q, b), _int(b.get("id"))),
        "/api/cod/payouts": lambda q, b: hub.payouts(me(q, b)),
        "/api/cod/payout": lambda q, b: hub.pay_out(me(q, b), _int(b.get("customer"))),
        "/api/invoices/generate": lambda q, b: hub.generate_invoices(me(q, b), str(b.get("period", ""))),
        "/api/driver/home": lambda q, b: hub.driver_home(me(q, b)),
        "/api/driver/start": lambda q, b: hub.start_route(me(q, b), _int(b.get("id"))),
        "/api/driver/close": lambda q, b: hub.close_route(me(q, b), _int(b.get("id"))),
        "/api/driver/pickup": lambda q, b: hub.pickup_collect(me(q, b), _int(b.get("stop")), [str(c) for c in b.get("codes", [])]),
        "/api/driver/deliver": lambda q, b: hub.deliver(me(q, b), _int(b.get("id")), str(b.get("otp", "")), str(b.get("receiver", "")), _f(b.get("cod")), str(b.get("note", ""))),
        "/api/shipment/reschedule": lambda q, b: hub.reschedule(me(q, b), _int(b.get("id")), str(b.get("day", "")), str(b.get("note", ""))),
        "/api/driver/fail": lambda q, b: hub.fail_delivery(me(q, b), _int(b.get("id")), str(b.get("reason", "")), str(b.get("note", ""))),
        "/api/driver/remit": lambda q, b: hub.remit(me(q, b)),
        "/api/driver/stats": lambda q, b: hub.driver_stats(me(q, b)),
        "/api/reports": lambda q, b: hub.reports(me(q, b)),
        "/api/activity": lambda q, b: hub.activity(me(q, b)),
        "/api/people": lambda q, b: hub.people(me(q, b)),
        "/api/people/active": lambda q, b: hub.set_active(me(q, b), _int(b.get("id")), bool(b.get("active"))),
        "/api/people/credit": lambda q, b: hub.set_credit(me(q, b), _int(b.get("id")), _f(b.get("limit")), bool(b.get("account"))),
        "/api/rates": lambda q, b: hub.rates(me(q, b)),
        "/api/rate/save": lambda q, b: hub.save_rate(me(q, b), _int(b.get("id")), _f(b.get("base")), _f(b.get("per_half"))),
        "/api/promo/save": lambda q, b: hub.save_promo(me(q, b), str(b.get("code", "")), _f(b.get("percent")), str(b.get("valid_until", "")), _int(b.get("uses"), 100)),
    }
    return routes
