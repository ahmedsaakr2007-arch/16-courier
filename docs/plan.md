# Plan (ParcelWay, courier and parcel tracking)

## Users
| User | What they do |
| --- | --- |
| Customer (cash or monthly account) | Public tracking, ship with a live quote, pickups, address book, invoices, claims, messages |
| Hub staff | Scan station, manifests, routes, exceptions, cash on delivery, network, claims, invoices |
| Driver | Today route with ordered stops, delivery code check, failed attempts, cash on hand, weekly stats |
| Admin | Reports, people and credit limits, rate cards, promos, activity log, claim decisions |

## Look
Three faces taken from real brands. Customer face and public tracking follow DHL: yellow #FFCC00, red #D40511, black #191919, a progress bar with the real stages and a scan timeline. Hub console follows FedEx: purple #4D148C with orange #FF6200 (Ship Manager style scanning and manifests). Driver app follows Bosta: near-black #111619 with lime #E2F813, large touch targets. Aramex red #DC291E marks exceptions. Light and dark modes keep every text and background pair readable.

## Data
30 SQLite tables: users, branches, vehicles, service_levels, rate_cards, promos, holidays, shipments, parcels, tracking_events, delivery_attempts, pickups, manifests, manifest_items, routes, route_stops, cod_collections, remittances, invoices, invoice_lines, claims, exceptions, address book, address changes, messages, notifications, watchers, activity log and more (data/schema.sql).

## Rules (T1-T20)
- T1  a waybill is "PW" + 9 digits + 1 check digit (the 9 digits modulo 7); a scan or search with a wrong check digit is refused
- T2  volumetric weight = L x W x H / 5000 per piece; the chargeable weight is the larger of actual and volumetric, rounded up to 0.5 kg
- T3  zone: 1 same city, 2 same region, 3 neighbouring regions, 4 far regions; price = base + extra half kilos x per-half-kilo, times the service multiplier
- T4  service levels have an SLA in working days (Friday and holidays do not count); after the cut-off hour the clock starts the next working day
- T5  surcharges: fuel 8%, remote city +25, COD fee 2% (min 10), insurance 1% of the declared value above 1,000, address change 15; tax 14%; a promo code takes a percent off the base price
- T6  limits: 30 kg per shipment, 120 cm longest side, declared value up to 50,000, COD up to 20,000, no prohibited category
- T7  status flow: created > picked_up > at_origin_hub > in_transit > at_dest_hub > out_for_delivery > delivered; a failed attempt returns to out_for_delivery or ends in returned; on_hold and cancelled are side exits
- T8  every scan must follow the flow (no jumping) and writes a tracking event with the place and the person
- T9  a pickup is booked for a future working day in a slot (09-12, 12-15, 15-18); a branch takes at most 6 per slot; it can be cancelled until it is collected
- T10 a linehaul manifest carries parcels that sit at its origin hub and are bound for its destination; a sealed manifest is locked; the arrival scan moves every parcel
- T11 a route holds at most 40 stops and at most the vehicle capacity in kg; a parcel is on one open route only
- T12 a delivery attempt that fails needs a reason; the third failed attempt sends the parcel back to the sender
- T13 delivery needs proof: the 4-digit code the recipient got, or a receiver name for parcels with no COD
- T14 COD: the driver collects exactly the COD amount; collections are handed in as one remittance, verified by the hub, and paid out to the sender minus the COD fee
- T15 a shipment can be cancelled until it is picked up; the price is refunded
- T16 a claim: lost after 5 days without a scan, damaged within 14 days of delivery, delay 2 or more days after the ETA; one claim per shipment, amount up to the declared value (delay: up to the shipping price)
- T17 an account customer is billed monthly; a paid invoice is locked; new shipments stop when the unpaid total passes the credit limit
- T18 a shipment is flagged late when it is past its ETA and not delivered; a late flag opens an exception for the hub
- T19 a return to sender creates a new shipment (waybill linked to the first) that costs half of the original delivery price
- T20 the delivery address can change until the parcel is out for delivery; it can move the parcel to another destination branch and costs the address change fee
