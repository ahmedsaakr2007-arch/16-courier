# ParcelWay - Courier and Parcel Tracking

Python app for courier companies: tracking timeline, shipping quotes, hub scanning, driver routes and cash on delivery.

## Live

https://parcelway-two.vercel.app

Demo account: `demo` / `demo1234`. Deployed on Vercel from this repo's `main` branch.

### Reading a deploy back

- **A push is live about 80 seconds after it lands.** A read-back inside that window shows the previous build, so it is a guess, not a read-back. Wait, then fetch `/app-core.js` and check for a marker from the commit you just pushed.
- **Cache-bust every capture** with a `?v=` that changes per push, and date the capture to that value. A screenshot without a `?v=` can be a cached page from before the push.
- **An export is a change and gets the same read-back as any other.** Commit `345b623` exists because `PW.foot = foot` was assigned before `var PW = window.PW` ran: every page rendered blank for about three minutes. One line is still a change.

---

## Run

    python app.py

Demo data is created on first run. All names and records in the demo data are made up.

---

## Desktop window

`python app.py` opens the app in a window of its own, never in a browser tab:

1. **pywebview** - a real desktop window (WebView2 on Windows). Install it once with
   `pip install pywebview`. The app still runs without it.
2. **Microsoft Edge or Google Chrome in app mode** - a window with no tabs and no
   address bar, used when pywebview is not installed.
3. **Your default browser** - the last resort, so the app always opens.

The server picks a free port every time, so all the projects can run at the same
time. Closing the window stops the server.

| Switch | What it does |
|---|---|
| `python app.py` | open the app window (the normal way) |
| `python app.py --browser` | use the default browser instead of a window |
| `python app.py --no-window` | serve only, open nothing (tests, servers) |
| `python app.py --check` | build everything and exit |

Building the .exe with auto-py-to-exe: **One File**, **Window Based**, Script
Location `app.py`, Additional Files `web` -> `web` and `data` -> `data`, an icon of your own
(this repository does not ship one), and in Advanced -> Hidden Imports add `webview`,
`webview.platforms.winforms`, `webview.platforms.edgechromium`, `clr` and
`clr_loader`. PyInstaller's bundled hooks then copy the WebView2 and .NET files
by themselves.

---

## Tracking states the customer sees

The customer never sees the eleven internal scan states. The tracking page shows
five: Received, In transit, Out for delivery, Delivered and Failed attempt.
Returned to sender and Cancelled keep their own labels, because a parcel on its
way back is not a failed attempt and a cancelled one was never received.
The scan-by-scan detail stays in the tracking history under the banner.

A failed delivery can be booked for another day from the customer's shipment
page with **Reschedule delivery**: pick a day and add a note, and the tracking
page then says when the parcel goes out again. The proof of delivery carries a
note next to the receiver name, and the tracking page shows it as Delivery note.

## Screens

| Screen | What it shows |
|---|---|
| `screenshots/shipment-list.png` | the customer's shipment list |
| `screenshots/tracking-result.png` | a public tracking result: the five-state banner, the progress bar, the facts with the receiver, the signature and the delivery note, and the start of the tracking history |

Both are 1280x800 light-mode window shots. The event history is the timeline on
that same tracking page, below the fold in a 1280x800 window, so the tracking
shot shows the page down to it rather than repeating the same page in a second
image.

## Diagrams

The four design diagrams for the project, drawn before the build, are in `docs/`:

![Use case diagram](docs/01-use-case-diagram.png)
![Activity diagram](docs/02-activity-diagram.png)
![Sequence diagram](docs/03-sequence-diagram.png)
![Data flow diagram](docs/04-data-flow-diagram.png)
