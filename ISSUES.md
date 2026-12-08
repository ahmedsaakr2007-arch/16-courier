# ParcelWay - issues, change list 02, section 21

## Fixed here

- **21.1 screenshots.** The README had no image. Added a Screens section and a
  short "Tracking states the customer sees" section.
- **21.3 five customer states.** The label map was one-to-one with the eleven
  internal states. The tracking banner now shows five: Received, In transit, Out
  for delivery, Delivered, Failed attempt. Returned to sender and Cancelled keep
  their own labels on purpose.
- **21.4 reschedule action.** "Reschedule requested" existed only as a failure
  reason. There is now a real action: hub method, API route, and a Reschedule
  delivery button on the customer's shipment page with a day and a note.
- **21.5 proof-of-delivery note.** The receiver name was stored and shown; there
  was no note. Added the column, the driver field, and the line on the tracking
  page.
- **Found while building, fixed:** the public tracking payload did not include
  the delivery note or the reschedule day, so neither could appear on the
  tracking page. `logic/shipping.py` `track()` now returns both.

## Checked and confirmed already done

- **21.2 public tracking box on the first screen, no login.** Confirmed:
  `web/app-core.js:111` `PW.gate` renders the tracking box on the landing screen
  with the line "Track with a waybill, no account needed" at
  `web/app-core.js:130`, and it calls `/api/track?code=` with no session. The
  customer's own Track page repeats it.
- **21.6 shipment creation form with sender, receiver, weight and a generated
  number.** Confirmed: `web/app-customer.js:186` `C.ship` is the ship form with
  the live quote, and the waybill rule is T1 in `logic/core.py:4` ("PW" + 9
  digits + a check digit), generated on creation.

## Disputed

None.

## Out of scope

None.
