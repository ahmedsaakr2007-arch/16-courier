"""Regenerate the four ParcelWay diagrams (needs Graphviz `dot` and matplotlib).

    python docs/make_diagrams.py
"""

from __future__ import annotations

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
FONT = "DejaVu Sans"
HEAD = f'bgcolor="white"; node [fontname="{FONT}", fontsize=11]; edge [fontname="{FONT}", fontsize=9, color="#54657a"];'

USE_CASE = f"""digraph usecase {{ rankdir=LR; {HEAD}
  o [label="Customer", shape=box, style="rounded,filled", fillcolor="#FFE680"];
  v [label="Hub staff", shape=box, style="rounded,filled", fillcolor="#DCCBF3"];
  d [label="Driver", shape=box, style="rounded,filled", fillcolor="#E2F813"];
  adm [label="Admin", shape=box, style="rounded,filled", fillcolor="#FFD0A8"];
  node [shape=ellipse, style=filled, fillcolor="white", color="#D40511"];
  a1 [label="Track by waybill"]; a2 [label="Quote and ship"]; a3 [label="Book pickup"]; a4 [label="Claims, invoices"];
  node [color="#4D148C"];
  b1 [label="Scan station"]; b2 [label="Manifests"]; b3 [label="Plan routes"]; b4 [label="Exceptions, COD"];
  node [color="#111619"];
  c1 [label="Deliver with code"]; c2 [label="Fail with reason"]; c3 [label="Hand over cash"];
  node [color="#FF6200"];
  e1 [label="Reports, rates, people"];
  o -> a1; o -> a2; o -> a3; o -> a4; v -> b1; v -> b2; v -> b3; v -> b4; d -> c1; d -> c2; d -> c3; adm -> e1;
}}"""

DATA_FLOW = f"""digraph dfd {{ rankdir=LR; {HEAD}
  user [label="Customer, hub, driver or admin", shape=box];
  web [label="Browser app\\n(HTML, CSS, JS)", shape=ellipse, style=filled, fillcolor="#FFE680"];
  api [label="JSON API", shape=ellipse, style=filled, fillcolor="#E6E6E6"];
  hub [label="ParcelWayHub\\nrules T1-T20", shape=ellipse, style=filled, fillcolor="#DCCBF3"];
  db [label="SQLite\\n30 tables", shape=cylinder, style=filled, fillcolor="#FFF1CC"];
  user -> web [label="clicks"]; web -> api [label="fetch"]; api -> hub [label="call"]; hub -> db [label="SQL"]; db -> hub; hub -> api; api -> web [label="JSON"];
}}"""

ACTIVITY = f"""digraph act {{ rankdir=TB; {HEAD} node [shape=box, style="rounded,filled", fillcolor="white", color="#D40511"];
  subgraph cluster_u {{ label="Customer and driver"; style=filled; fillcolor="#F4F4F4"; a1 [label="Quote, ship"]; a2 [label="Hand parcel to courier"]; a3 [label="Receive with code"]; }}
  subgraph cluster_s {{ label="System"; style=filled; fillcolor="#DCCBF3"; b1 [label="T2-T6: weight, zone, price, limits"]; b2 [label="T7-T8: scan flow, linehaul T10"]; b3 [label="T11-T14: route, proof, COD"]; }}
  a1 -> b1 -> a2 -> b2 -> b3 -> a3;
}}"""

def render_dot(name: str, src: str) -> None:
    path = os.path.join(HERE, name + ".dot")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(src)
    subprocess.run(["dot", "-Tpng", "-Gdpi=130", path, "-o", os.path.join(HERE, name + ".png")], check=True)


def sequence() -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    actors = ["Customer", "Browser", "API", "ParcelWayHub", "SQLite"]
    msgs = [(0, 1, "click Confirm"), (1, 2, "POST /api/shipment/create"), (2, 3, "create_shipment()"), (3, 4, "rates, limits, credit (T2-T6, T17)"), (4, 3, "rows"), (3, 4, "INSERT shipment, parcels, event"), (3, 2, "waybill + code"), (2, 1, "JSON"), (1, 0, "show label")]
    fig, ax = plt.subplots(figsize=(11, 7))
    for i, a in enumerate(actors):
        ax.text(i, 0.3, a, ha="center", fontsize=11, bbox=dict(boxstyle="round", fc="#DCE8FF", ec="#D40511"))
        ax.plot([i, i], [0, -len(msgs) - 0.5], color="#9ca3af", lw=1, ls="--")
    for n, (a, b, t) in enumerate(msgs):
        y = -n - 0.5
        ax.annotate("", xy=(b, y), xytext=(a, y), arrowprops=dict(arrowstyle="->", color="#D40511"))
        ax.text((a + b) / 2, y + 0.1, t, ha="center", fontsize=9)
    ax.set_xlim(-0.5, 4.5)
    ax.set_ylim(-len(msgs) - 1, 1)
    ax.axis("off")
    fig.savefig(os.path.join(HERE, "03-sequence-diagram.png"), dpi=130, bbox_inches="tight")


if __name__ == "__main__":
    render_dot("01-use-case-diagram", USE_CASE)
    render_dot("02-activity-diagram", ACTIVITY)
    render_dot("04-data-flow-diagram", DATA_FLOW)
    sequence()
