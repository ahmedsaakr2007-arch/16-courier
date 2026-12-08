# ParcelWay - change list 02, section 21

Built from `ahmedsaakr2007-arch/16-courier` at commit `1a481a4`. Full files, not
patches. No password, key, token or `.env` is in this zip; the demo database
(`parcelway.db`), `__pycache__` and `.pytest_cache` are not either - the app
creates and seeds the database on first run.

## 21.1 README screenshots

`README.md` gains a **Screens** section with two 1280x800 light-mode window
shots, the shipment list and a public tracking result. The event history is the
timeline on that same tracking page and sits below the fold at 1280x800, so the
tracking shot carries the page down to it rather than a second copy of the page.
This app has a phone-width layout only for the driver side, which this change
list does not touch, so no 390-wide shot.

## 21.3 Five customer-facing states

- `web/app-core.js`: new `PW.CUST` map. Created, Picked up and At origin hub read
  **Received**; In transit and At destination hub read **In transit**; Out for
  delivery, Delivered and Failed attempt read as themselves; On hold reads
  **In transit**. The tracking banner uses it instead of the eleven one-to-one
  labels. Judgment call: **Returned to sender** and **Cancelled** keep their own
  labels rather than folding into Failed attempt, because a parcel on its way
  back is not a failed attempt and a cancelled one was never received. The scan
  history under the banner still shows every internal step.
- `PW.STATUS` is unchanged and still drives the timeline and the staff screens,
  so the hub and the driver see the internal states.

## 21.4 Reschedule action on a failed delivery

- `logic/delivery.py`: new `reschedule(uid, sid, day, note)`. Only a parcel in
  failed_attempt or on_hold can be rescheduled, the day must be today or later,
  and it writes `reschedule_for` and the new `eta`, adds a **Delivery
  rescheduled** tracking event without moving the status, notifies the customer
  and writes the activity log.
- `data/schema.sql`: `shipments.reschedule_for` and `shipments.pod_note`.
- `ui/api.py`: new route `/api/shipment/reschedule`.
- `web/app-core.js`: new `PW.rescheduleForm`; `web/app-customer.js` shows a
  **Reschedule delivery** button on a failed or held shipment, with a day and a
  note.

## 21.5 Note on the proof of delivery

- `logic/delivery.py`: `deliver()` takes a note, stores it in `pod_note` and puts
  it in the delivered tracking event.
- `web/app-driver.js`: the Deliver dialog has a **Note on the proof of delivery**
  field.
- `web/app-core.js` and `logic/shipping.py`: the tracking payload carries
  `pod_note` and `reschedule_for`, and the tracking page shows them as **Delivery
  note** and **Going out again**.

## Fixed defect found while building

The public tracking payload did not carry the two new fields, so the tracking
page showed neither the delivery note nor the day a parcel goes out again even
though both were stored. `logic/shipping.py` `track()` now returns them.

## Tests

`tests/test_hub.py` gains `test_t21_reschedule_and_proof_note`: a parcel that is
out for delivery cannot be rescheduled, a failed one can, the day must not be in
the past, the reschedule writes the day, the eta and a Delivery rescheduled event
without moving the status, and a delivery with a note stores it as the proof of
delivery.

    python -m pytest tests -q   ->  41 passed, 1 skipped
    python app.py --check       ->  App built OK: 75 actions

## Out of scope, left alone

21.2 (public tracking box on the first screen, no login) and 21.6 (shipment form
with a generated waybill) were checked in this repo and were already there; see
ISSUES.md.
