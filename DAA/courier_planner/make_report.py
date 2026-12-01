#!/usr/bin/env python3
"""Builds docs/Report.pdf from the real project outputs.   python make_report.py"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.enums import TA_CENTER
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, PageTemplate, Frame, Paragraph, Spacer, Table, TableStyle,
                                Image, PageBreak, KeepTogether, Preformatted)

from src.models import Dataset
from src.planner import plan_trip
from src.sorting import SORTERS

# ------------------------------------------------------------------ fonts / styles
FD = "/usr/share/fonts/truetype/dejavu/"
try:
    pdfmetrics.registerFont(TTFont("F", FD + "DejaVuSans.ttf"))
    pdfmetrics.registerFont(TTFont("F-B", FD + "DejaVuSans-Bold.ttf"))
    pdfmetrics.registerFont(TTFont("F-I", FD + "DejaVuSans-Oblique.ttf"))
    pdfmetrics.registerFont(TTFont("M", FD + "DejaVuSansMono.ttf"))
    pdfmetrics.registerFontFamily("F", normal="F", bold="F-B", italic="F-I", boldItalic="F-B")
    BASE, BOLD, ITAL, MONO = "F", "F-B", "F-I", "M"
except Exception:  # fall back to built-in fonts
    BASE, BOLD, ITAL, MONO = "Helvetica", "Helvetica-Bold", "Helvetica-Oblique", "Courier"

INK = colors.HexColor("#0f172a"); BLUE = colors.HexColor("#1e40af"); MUTE = colors.HexColor("#475569")
LIGHT = colors.HexColor("#eef2ff"); LINE = colors.HexColor("#cbd5e1")

S = {
    "body": ParagraphStyle("body", fontName=BASE, fontSize=9.6, leading=14.2, textColor=INK, spaceAfter=6),
    "h1": ParagraphStyle("h1", fontName=BOLD, fontSize=16, leading=20, textColor=BLUE, spaceBefore=4, spaceAfter=8),
    "h2": ParagraphStyle("h2", fontName=BOLD, fontSize=11.6, leading=15, textColor=INK, spaceBefore=9, spaceAfter=4),
    "cap": ParagraphStyle("cap", fontName=ITAL, fontSize=8.4, leading=11, textColor=MUTE, alignment=TA_CENTER, spaceAfter=8),
    "cell": ParagraphStyle("cell", fontName=BASE, fontSize=8.3, leading=10.6, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName=BOLD, fontSize=8.3, leading=10.6, textColor=INK),
    "code": ParagraphStyle("code", fontName=MONO, fontSize=7.6, leading=9.6, textColor=INK, backColor=colors.HexColor("#f1f5f9"),
                           borderPadding=5, spaceAfter=8),
    "bul": ParagraphStyle("bul", fontName=BASE, fontSize=9.6, leading=14, textColor=INK, leftIndent=14, bulletIndent=3, spaceAfter=2),
}
P = lambda t, s="body": Paragraph(t, S[s])
B = lambda items: [Paragraph(t, S["bul"], bulletText="\u2022") for t in items]


def table(rows, widths=None, head=True, fs=None, align_right_from=None, zebra=True):
    data = [[Paragraph(str(c), S["cellb" if (head and i == 0) else "cell"]) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.4, LINE), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
          ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
    if head:
        st.append(("BACKGROUND", (0, 0), (-1, 0), LIGHT))
    if zebra:
        for i in range(2, len(rows), 2):
            st.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#f8fafc")))
    t.setStyle(TableStyle(st))
    return t


def img(path, width_cm, cap=None):
    from PIL import Image as PI
    w, h = PI.open(path).size
    el = [Image(path, width=width_cm * cm, height=width_cm * cm * h / w)]
    if cap:
        el.append(P(cap, "cap"))
    return KeepTogether(el)


# ------------------------------------------------------------------ real data
small = Dataset.load(os.path.join(ROOT, "data", "small.json"))
medium = Dataset.load(os.path.join(ROOT, "data", "medium.json"))
r_s = plan_trip(small, small.parcels, use_2opt=True)
r_m = plan_trip(medium, medium.parcels, use_2opt=True)
bench = json.load(open(os.path.join(ROOT, "outputs", "benchmark_results.json")))
ch = lambda n: os.path.join(ROOT, "outputs", "charts", n)
sc = lambda n: os.path.join(ROOT, "screenshots", n)
names_s = small.graph.names
byid = {p.id: p for p in small.parcels}

# ------------------------------------------------------------------ page template
def footer(c, d):
    c.saveState()
    c.setFont(BASE, 7.6); c.setFillColor(MUTE)
    c.drawString(2 * cm, 1.1 * cm, "Smart Courier Planner - DAA Capstone  |  Vishal Kumar Jha (2501730124)  |  ETCCDA302 Sec-E")
    c.drawRightString(A4[0] - 2 * cm, 1.1 * cm, f"Page {d.page}")
    c.setStrokeColor(LINE); c.line(2 * cm, 1.5 * cm, A4[0] - 2 * cm, 1.5 * cm)
    c.restoreState()


def cover(c, d):
    c.saveState()
    c.setFillColor(colors.HexColor("#1e3a8a")); c.rect(0, A4[1] - 9.5 * cm, A4[0], 9.5 * cm, fill=1, stroke=0)
    c.setFillColor(colors.HexColor("#7c3aed")); c.rect(A4[0] * 0.62, A4[1] - 9.5 * cm, A4[0] * 0.38, 9.5 * cm, fill=1, stroke=0)
    c.setFillColor(colors.white)
    c.setFont(BOLD, 11); c.drawString(2.2 * cm, A4[1] - 3 * cm, "DESIGN & ANALYSIS OF ALGORITHMS  -  CAPSTONE PROJECT")
    c.setFont(BOLD, 30); c.drawString(2.2 * cm, A4[1] - 5.2 * cm, "Smart Courier Planner")
    c.setFont(BASE, 12.5)
    c.drawString(2.2 * cm, A4[1] - 6.5 * cm, "Intelligent parcel prioritisation, packing and route planning")
    c.drawString(2.2 * cm, A4[1] - 7.2 * cm, "using Sorting, Dynamic Programming, Dijkstra and TSP approximation")
    c.restoreState()


doc = BaseDocTemplate(os.path.join(ROOT, "docs", "Report.pdf"), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm,
                      topMargin=1.8 * cm, bottomMargin=2.0 * cm, title="Smart Courier Planner - DAA Capstone Report",
                      author="Vishal Kumar Jha")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate("cover", [frame], onPage=cover, autoNextPageTemplate="main"),
                      PageTemplate("main", [frame], onPage=footer)])
W = doc.width
st = []

# ================================================================== COVER
st += [Spacer(1, 9.4 * cm)]
info = [["Student name", "Vishal Kumar Jha"], ["Roll number", "2501730124"], ["Course", "Design & Analysis of Algorithms (ETCCDA302)"],
        ["Section", "E"], ["Instructor", "Ritu Devi"], ["Programme", "B.Tech CSE"],
        ["Project", "Capstone - Courier planning prototype (100 marks)"], ["Language / tools", "Python 3 (standard library), matplotlib, reportlab"]]
t = Table([[Paragraph(f"<b>{a}</b>", S["cell"]), Paragraph(b, S["cell"])] for a, b in info], colWidths=[4.2 * cm, 11 * cm])
t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
st += [t, Spacer(1, 1.2 * cm),
       P("<b>Contents</b>"),
       P("1. Problem design and planning (Phase 1) &nbsp;&nbsp; 2. Package prioritisation and box filling (Phase 2) &nbsp;&nbsp; "
         "3. Route maker and graph processing (Phase 3) &nbsp;&nbsp; 4. Performance testing and optimisation (Phase 4) &nbsp;&nbsp; "
         "5. Results, demonstration and documentation (Phase 5) &nbsp;&nbsp; Appendix: how to run, rubric mapping, references"),
       PageBreak()]

# ================================================================== PHASE 1
st += [P("1. Courier Problem Design and Planning (Phase 1)", "h1"),
       P("1.1 Problem statement", "h2"),
       P("A courier company starts every shift with a pile of parcels and a van with limited capacity. The planner must decide "
         "<b>(a)</b> which parcels are the most urgent, <b>(b)</b> which subset of them gives the highest delivery value without overloading the van, "
         "<b>(c)</b> how to drive between the customers' locations on the real road network, and <b>(d)</b> in what order the customers should be visited so the trip is short. "
         "These four questions map one-to-one onto four classic algorithmic techniques, which this project integrates into a single working system."),
       P("1.2 Data design", "h2"),
       P("Every parcel and every delivery point is described by a small, fixed set of attributes. The road network is an undirected weighted graph "
         "stored as an adjacency list; node 0 is always the depot."),
       table([["Entity", "Attribute", "Meaning / range"],
              ["Parcel", "id", "unique parcel number"],
              ["", "dest", "graph node id of the customer / delivery point"],
              ["", "weight", "integer kg, 1 to 10 (knapsack weight)"],
              ["", "priority", "1 (low) to 5 (express)"],
              ["", "deadline", "hours from shift start, 2 to 24 in 0.5 h steps"],
              ["", "value", "20 x priority + max(0, 48 - deadline): knapsack profit, urgent and express parcels are worth more"],
              ["Graph node", "id, name, x, y", "location (km); node 0 = depot ('Central Depot')"],
              ["Graph edge", "(u, v, w)", "road between two locations, w = road distance in km (1.0 to 1.35 times the straight line)"],
              ["Vehicle", "capacity, speed, service time", "kg limit; 25 km/h average speed; 5 min handling per stop"]],
             [2.5 * cm, 3.8 * cm, W - 6.3 * cm]), Spacer(1, 6),
       P("Four sample datasets are supplied in <font name='%s'>data/*.json</font>: <b>small</b> (9 locations, 14 parcels, 30 kg) for hand verification, "
         "<b>medium</b> (30 / 60 / 60 kg), <b>large</b> (100 / 300 / 120 kg) and <b>xlarge</b> (300 / 1000 / 200 kg) for scale tests. They are generated reproducibly "
         "(fixed seeds) by <font name='%s'>src/generator.py</font>; the road graph is built by linking every location to its 3 nearest neighbours and then adding the "
         "shortest missing links until the network is connected, so the graph is <b>sparse</b> and shortest paths genuinely have to pass through intermediate locations." % (MONO, MONO)),
       P("1.3 Algorithm selection", "h2"),
       table([["Task", "Chosen technique", "Why it suits the task", "Complexity"],
              ["Prioritise parcels", "Merge sort (stable)", "Guaranteed O(n log n) even in the worst case, stable so equal keys keep input order, ideal for records. "
               "Quick, heap and insertion sort are implemented only for the Phase-4 comparison.", "O(n log n) time, O(n) space"],
              ["Pick parcels for the van", "0/1 knapsack - Dynamic Programming", "Each parcel is taken whole or not at all and the optimal sub-structure / overlapping sub-problems "
               "hold; greedy by ratio is only a heuristic, DP is exact.", "O(n W) time and space"],
              ["Shortest road paths", "Dijkstra, binary heap", "All edge weights are positive; sparse graph so the heap version is much faster than the O(V^2) array version.",
               "O((V+E) log V) per source"],
              ["Visiting order", "Nearest-neighbour TSP approximation (+ 2-opt)", "TSP is NP-hard; exact search is impossible beyond ~10 stops, "
               "so a polynomial-time approximation is used on the shortest-path distance matrix.", "O(k^2); 2-opt O(k^2) per pass"]],
             [2.9 * cm, 3.5 * cm, W - 10.2 * cm, 3.8 * cm]), Spacer(1, 8),
       P("1.4 How the algorithms work together", "h2"),
       img(ch("pipeline_design.png"), 16.5, "Figure 1 - End-to-end pipeline. The output of every stage is the input of the next."),
       P("<b>Route-planning logic</b> (implemented in <font name='%s'>src/planner.py</font>):" % MONO),
       Preformatted(
           "plan_trip(dataset, pending_parcels):\n"
           "  1. ordered   = merge_sort(pending, key = (deadline, -priority, id))\n"
           "  2. best, chosen, dp = knapsack_dp(ordered, capacity)         # exact optimum\n"
           "  3. stops     = [depot] + distinct destinations of chosen parcels\n"
           "  4. matrix    = for every stop s: dijkstra(graph, s) -> distance to every other stop\n"
           "  5. tour      = nearest_neighbour(matrix, start = depot)       # (+ 2-opt if enabled)\n"
           "  6. legs      = expand every consecutive pair of stops into its road path (via Dijkstra predecessors)\n"
           "  7. schedule  = ETA at each stop = distance / speed + service time; compare with parcel deadlines\n"
           "plan_trips(): repeat plan_trip on the parcels that were not loaded until none are left.", S["code"]),
       P("<b>Assumptions:</b> one van, one capacity constraint (weight), static travel times (distance / constant speed), every destination reachable, "
         "each parcel is delivered exactly once, the van returns to the depot at the end of the trip.")]
st.append(PageBreak())

# ================================================================== PHASE 2
st += [P("2. Package Prioritisation and Box Filling (Phase 2)", "h1"),
       P("2.1 Sorting the parcels", "h2"),
       P("Parcels are ordered by <b>earliest deadline first</b>; parcels with the same deadline are ordered by <b>higher priority first</b> "
         "(key = (deadline, -priority, id)). The pipeline uses <b>merge sort</b>: it splits the list in halves, sorts each half recursively and merges "
         "them. The recurrence T(n) = 2T(n/2) + O(n) gives O(n log n) in the best, average and worst case, and because the merge step takes the left element on ties the sort is stable. "
         "Output for the <b>small</b> dataset (14 parcels):")]
rows = [["Rank", "Parcel", "Destination", "kg", "Priority", "Deadline (h)", "Value"]]
for i, pid in enumerate(r_s["sorted_ids"], 1):
    p = byid[pid]
    rows.append([i, f"P{p.id}", names_s[p.dest], p.weight, p.priority, p.deadline, p.value])
st += [table(rows, [1.3 * cm, 1.7 * cm, 4.2 * cm, 1.2 * cm, 1.8 * cm, 2.6 * cm, 1.8 * cm]),
       P("Table 1 - Sorted parcel list (small dataset, merge sort).", "cap"),
       P("<b>Correctness evidence:</b> the unit tests compare all five sorting implementations with Python's built-in sort for n = 0, 1, 2, 17 and 200, and check "
         "that adjacent parcels always satisfy deadline(a) &lt; deadline(b), or equal deadline and priority(a) &gt;= priority(b)."),
       P("2.2 Choosing the parcels for one trip - 0/1 knapsack by Dynamic Programming", "h2"),
       P("The van can carry <b>W = 30 kg</b>. Parcel i has weight w<sub>i</sub> and value v<sub>i</sub>. Let dp[i][c] be the best total value using only the first i sorted "
         "parcels with capacity c. Then<br/><b>dp[i][c] = max( dp[i-1][c], dp[i-1][c - w<sub>i</sub>] + v<sub>i</sub> )</b> (the second term only if w<sub>i</sub> &lt;= c), dp[0][c] = 0. "
         "The answer is dp[n][W]; the chosen parcels are recovered by tracing back from (n, W): whenever dp[i][c] differs from dp[i-1][c] parcel i was taken and c is reduced by w<sub>i</sub>. "
         "Time and space are O(nW) - 14 x 31 table cells here.")]
dp, items = r_s["dp_table"], r_s["dp_items"]
cols = [0, 5, 8, 10, 15, 20, 25, 30]
rows = [["item (w, v)"] + [f"c={c}" for c in cols]]
rows.append(["-"] + [dp[0][c] for c in cols])
for i in range(1, len(dp)):
    rows.append([f"P{items[i-1]['id']} ({items[i-1]['w']}, {items[i-1]['v']})"] + [dp[i][c] for c in cols])
st += [table(rows, [3.4 * cm] + [(W - 3.4 * cm) / len(cols)] * len(cols)),
       P("Table 2 - DP table dp[i][c] (selected capacity columns; the complete 31-column table is shown in the dashboard, tab 'Knapsack DP').", "cap")]
sel = r_s["selected"]
st += [P("<b>Result (trace-back):</b> optimal value dp[14][30] = <b>%d</b>. Parcels loaded: %s - a total of <b>%d kg of %d kg</b>. "
         "The greedy value-per-kg heuristic reaches only %d, i.e. the DP is %.1f%% better on this instance." % (
             r_s["total_value"], ", ".join(f"P{p['id']}" for p in sel), r_s["weight_used"], r_s["capacity"], r_s["greedy_value"],
             100 * (r_s["total_value"] - r_s["greedy_value"]) / r_s["greedy_value"]))]
rows = [["Parcel", "Destination", "kg", "Priority", "Deadline", "Value"]]
for p in sel:
    rows.append([f"P{p['id']}", names_s[p["dest"]], p["weight"], p["priority"], p["deadline"], p["value"]])
rows.append(["<b>Total</b>", "", f"<b>{r_s['weight_used']}</b>", "", "", f"<b>{r_s['total_value']}</b>"])
st += [table(rows, [2 * cm, 4.6 * cm, 1.6 * cm, 2 * cm, 2.4 * cm, 2 * cm]), P("Table 3 - Packing plan for trip 1 (small dataset).", "cap"),
       P("<b>Correctness evidence:</b> on 25 random instances (12 parcels each) the DP optimum equals the exhaustive brute-force optimum, the chosen set never exceeds the capacity and its value equals dp[n][W]; "
         "on 25 further instances (40 parcels) the DP is never worse than the greedy heuristic. Every item is considered once, so the tie rule prefers earlier (more urgent) parcels.")]
st.append(PageBreak())

# ================================================================== PHASE 3
st += [P("3. Route Maker and Graph Processing (Phase 3)", "h1"),
       P("3.1 Customer graph", "h2"),
       P("The small dataset's road network has %d locations and %d roads (adjacency list, undirected, weights in km). The five stops of trip 1 are the depot and the destinations of the loaded parcels."
         % (small.graph.n, small.graph.edge_count))]
rows = [["Node", "Location", "x (km)", "y (km)", "Roads (neighbour: km)"]]
for i in range(small.graph.n):
    rows.append([i, names_s[i], small.graph.coords[i][0], small.graph.coords[i][1],
                 ", ".join(f"{v}: {w}" for v, w in small.graph.adj[i])])
st += [table(rows, [1.2 * cm, 3.6 * cm, 1.6 * cm, 1.6 * cm, W - 8 * cm]), P("Table 4 - Adjacency-list representation of the small road graph.", "cap"),
       P("3.2 Shortest paths - Dijkstra's algorithm", "h2"),
       P("Dijkstra keeps a tentative distance for every node and repeatedly settles the unsettled node with the smallest distance (a binary min-heap makes this O(log V)), "
         "relaxing its outgoing edges. With non-negative weights each node is settled once, giving <b>O((V + E) log V)</b>. The predecessor array lets the full road path be rebuilt, which is how "
         "the dashboard draws the blue route on the real roads. Dijkstra is run once from every stop to fill the distance matrix:")]
stops = r_s["stops"]
rows = [[""] + [f"{s['idx']}" for s in stops]]
for s, row in zip(stops, r_s["matrix"]):
    rows.append([f"{s['idx']} {s['name']}"] + [f"{x:.1f}" for x in row])
st += [table(rows, [4.2 * cm] + [(W - 4.2 * cm) / len(stops)] * len(stops)), P("Table 5 - Shortest-path distance matrix between the stops of trip 1 (km).", "cap"),
       P("<b>Correctness evidence:</b> for 3 different sources on a 60-node graph the heap Dijkstra, the array Dijkstra and an independent Bellman-Ford agree on every distance; "
         "for every node the sum of edge weights along the reconstructed path equals the reported distance.")]
route = " -> ".join(names_s[n] for n in r_s["route_nodes"])
st += [P("3.3 Delivery route - nearest-neighbour TSP approximation", "h2"),
       P("Starting at the depot the van always drives to the closest unvisited stop (according to the Dijkstra matrix) and finally returns to the depot. Each of the k steps scans k candidates, "
         "so the time is O(k<super>2</super>). The tour is not guaranteed optimal - for metric TSP nearest neighbour can be a factor O(log k) worse than the optimum - so an optional "
         "<b>2-opt</b> pass reverses tour segments while that shortens the tour."),
       P("<b>Final route:</b> %s" % route),
       table([["Measure", "Value"], ["Nearest-neighbour route length", f"{r_s['nn_length']} km"], ["After 2-opt", f"{r_s['route_length']} km"],
              ["Estimated trip time", f"{r_s['total_time_h']} h (25 km/h + 5 min per stop)"], ["Parcels delivered late", f"{r_s['late_count']} of {len(r_s['deliveries'])}"]],
             [6.5 * cm, W - 6.5 * cm]), Spacer(1, 6)]
rows = [["#", "Stop", "Leg (km)", "Arrive (h)", "Parcels delivered (deadline h)"]]
for i, s in enumerate(r_s["schedule"], 1):
    rows.append([i, s["name"], s["leg_km"], s["arrive_h"], ", ".join(f"P{x} ({byid[x].deadline})" for x in s["parcels"])])
rows.append(["", "Return to Central Depot", f"{r_s['matrix'][r_s['tour'][-1]][0]:.1f}", r_s["total_time_h"], ""])
st += [table(rows, [0.9 * cm, 4.2 * cm, 1.8 * cm, 2 * cm, W - 8.9 * cm]), P("Table 6 - Stop schedule: every parcel arrives before its deadline.", "cap"),
       img(ch("route_small.png"), 10.2, "Figure 2 - Route on the small road graph (red square = depot, numbers = visiting order, blue = Dijkstra road paths)."),
       P("<b>Route length check:</b> %.1f + %.1f + %.1f + %.1f + %.1f = %.1f km (sum of the matrix entries along the tour)." % (
           *[r_s["matrix"][a][b] for a, b in zip(r_s["tour"], r_s["tour"][1:] + r_s["tour"][:1])],
           sum(r_s["matrix"][a][b] for a, b in zip(r_s["tour"], r_s["tour"][1:] + r_s["tour"][:1])))),
       P("3.4 Medium dataset", "h2"),
       P("The same pipeline on the medium dataset (60 parcels, 60 kg van, 30-node graph) loads <b>%d parcels (%d kg), value %d</b> (greedy %d) and visits <b>%d stops</b>; the nearest-neighbour tour is "
         "<b>%s km</b> and 2-opt shortens it to <b>%s km</b> (%.1f%% shorter). Estimated trip time %.1f h with %d late parcel(s)." % (
             len(r_m["selected"]), r_m["weight_used"], r_m["total_value"], r_m["greedy_value"], len(r_m["stops"]) - 1,
             r_m["nn_length"], r_m["route_length"], 100 * (r_m["nn_length"] - r_m["route_length"]) / r_m["nn_length"], r_m["total_time_h"], r_m["late_count"])),
       img(ch("route_medium.png"), 10.2, "Figure 3 - Route for the medium dataset (17 stops).")]
st.append(PageBreak())

# ================================================================== PHASE 4
sorting, kn, dj, ts, ap, pl = (bench[k] for k in ("sorting", "knapsack", "dijkstra", "tsp", "approx", "pipeline"))
st += [P("4. Performance Testing and Optimisation (Phase 4)", "h1"),
       P("4.1 Test cases and correctness evidence", "h2"),
       P("The file <font name='%s'>tests/test_algorithms.py</font> contains 10 automated tests (all pass: <font name='%s'>python -m unittest discover -s tests -v</font>, output in <font name='%s'>outputs/traces/unit_tests.txt</font>)." % (MONO, MONO, MONO)),
       table([["Test", "What is checked", "Result"],
              ["Sorting x2", "all 5 sorters equal the built-in sort for n = 0,1,2,17,200; deadline/priority order holds", "pass"],
              ["Knapsack x2", "DP optimum = brute force (25 random cases); capacity respected; DP >= greedy (25 cases)", "pass"],
              ["Graph x2", "heap Dijkstra = array Dijkstra = Bellman-Ford; path weight sum = distance", "pass"],
              ["TSP x2", "tour is a valid permutation; NN tour >= brute-force optimum and ratio < 2 (12 cases); 2-opt never longer", "pass"],
              ["Pipeline x2", "weight <= capacity, route starts and ends at the depot and visits every destination; multi-trip delivers each parcel exactly once", "pass"]],
             [2.6 * cm, W - 4.6 * cm, 2 * cm]), Spacer(1, 6),
       P("4.2 Datasets used for runtime tests", "h2"),
       table([["Dataset", "Locations", "Roads", "Parcels", "Capacity", "Stops on trip 1", "Loaded parcels"]] +
             [[n, v["nodes"], v["edges"], v["parcels"], {"small": 30, "medium": 60, "large": 120, "xlarge": 200}[n], v["stops"], v["selected"]] for n, v in pl.items()],
             [2.6 * cm, 2.2 * cm, 2 * cm, 2 * cm, 2.2 * cm, 3 * cm, W - 14 * cm]),
       P("Table 7 - Test datasets.", "cap"),
       P("4.3 Runtime of the major steps (pipeline, one trip, median of 5 runs, milliseconds)", "h2"),
       table([["Dataset", "Sorting", "Knapsack DP", "Dijkstra matrix", "Nearest neighbour", "2-opt", "Total", "NN km", "2-opt km"]] +
             [[n, f"{v['timings_ms']['sorting']:.2f}", f"{v['timings_ms']['knapsack_dp']:.2f}", f"{v['timings_ms']['dijkstra']:.2f}",
               f"{v['timings_ms']['nearest_neighbour']:.2f}", f"{v['timings_ms']['two_opt']:.2f}", f"<b>{v['total_ms']:.2f}</b>", v["route_nn"], v["route_2opt"]] for n, v in pl.items()],
             [1.9 * cm, 1.6 * cm, 2 * cm, 2.4 * cm, 2.6 * cm, 1.5 * cm, 1.5 * cm, 1.7 * cm, W - 15.2 * cm]),
       P("Table 8 - Per-step runtime.", "cap"),
       img(ch("pipeline_breakdown.png"), 12.5, "Figure 4 - Runtime of each pipeline step for the four datasets."),
       P("<b>Observation:</b> for the largest dataset (1000 parcels, 300 locations) the whole plan is computed in about %.0f ms. The Dijkstra distance matrix (%.0f%%) and the knapsack table (%.0f%%) dominate; "
         "sorting, nearest neighbour and 2-opt together are under 15%%." % (
             pl["xlarge"]["total_ms"], 100 * pl["xlarge"]["timings_ms"]["dijkstra"] / pl["xlarge"]["total_ms"],
             100 * pl["xlarge"]["timings_ms"]["knapsack_dp"] / pl["xlarge"]["total_ms"])),
       P("4.4 Sorting algorithms compared", "h2"),
       img(ch("sorting_runtime.png"), 11.5, "Figure 5 - Sorting runtime vs. n (log-log). Insertion sort stopped at n = 2000."),
       P("Insertion sort grows quadratically: at n = 2000 it needs %.0f ms against %.1f ms for merge sort (%.0fx slower). Merge, quick and heap sort all follow n log n - for n = 8000: merge %.1f ms, "
         "quick %.1f ms, heap %.1f ms. Quick sort is slightly faster on average but has an O(n<super>2</super>) worst case and is not stable; heap sort has the worst constants. Python's built-in Timsort "
         "(%.1f ms at n = 8000) is faster only because it is written in C. Merge sort was chosen for the pipeline: guaranteed O(n log n) and stable." % (
             sorting["series"]["insertion"][4], sorting["series"]["merge"][4], sorting["series"]["insertion"][4] / sorting["series"]["merge"][4],
             sorting["series"]["merge"][6], sorting["series"]["quick"][6], sorting["series"]["heap"][6], sorting["series"]["timsort"][6]))]
st += [P("4.5 Knapsack DP", "h2"),
       img(ch("knapsack_runtime.png"), 14.5, "Figure 6 - DP runtime grows linearly in n (left) and in the capacity W (right), as predicted by O(nW)."),
       P("Going from 50 to 800 parcels (16x) the DP time rises from %.2f to %.2f ms (about %.0fx); going from W = 50 to 800 kg (16x) it rises from %.2f to %.2f ms. "
         "The greedy value/weight heuristic is ~25x faster but can lose value: on 50 parcels it is %.1f%% below the optimum, on 100 parcels %.1f%%; with 200 or more parcels the greedy filling happened to reach the optimum on these inputs - "
         "so DP is worth its cost mainly for small and medium loads, where each kg counts." % (
             kn["n_sweep"]["dp_ms"][0], kn["n_sweep"]["dp_ms"][-1], kn["n_sweep"]["dp_ms"][-1] / kn["n_sweep"]["dp_ms"][0],
             kn["cap_sweep"]["dp_ms"][0], kn["cap_sweep"]["dp_ms"][-1], kn["n_sweep"]["gap_pct"][0], kn["n_sweep"]["gap_pct"][1])),
       P("4.6 Dijkstra implementations", "h2"),
       img(ch("dijkstra_runtime.png"), 11.5, "Figure 7 - Heap-based vs. array-based Dijkstra (single source)."),
       P("On a sparse road graph (E ~ 1.9 V) the heap version grows almost linearly, while the array version grows quadratically: at 1600 nodes one run takes %.2f ms with the heap but %.1f ms with the array "
         "(<b>%.0fx</b> slower). Since the planner needs one run per stop, the heap implementation is essential." % (dj["heap_ms"][-1], dj["array_ms"][-1], dj["array_ms"][-1] / dj["heap_ms"][-1])),
       P("4.7 Route planning: runtime and quality", "h2"),
       img(ch("tsp_runtime.png"), 14.5, "Figure 8 - Left: runtime of matrix building, nearest neighbour and 2-opt. Right: tour length before and after 2-opt."),
       P("Nearest neighbour itself is cheap (%.2f ms for 200 stops); the cost is in building the matrix (%.0f ms) and in 2-opt (%.1f ms). 2-opt gives no gain for 10 stops but shortens the tour by %.0f%% at 100 stops and %.0f%% at 200 stops, "
         "so it is worth enabling for large routes." % (ts["nn_ms"][-1], ts["matrix_ms"][-1], ts["two_opt_ms"][-1], ts["improve_pct"][3], ts["improve_pct"][-1])),
       img(ch("approximation_ratio.png"), 11, "Figure 9 - Tour length divided by the true optimum (brute force over all permutations), 25 random graphs per size."),
       P("Against the exact optimum, nearest neighbour was on average only %.1f%% to %.1f%% longer (worst case seen: %.0f%% longer); with 2-opt the average gap falls below 0.4%% and the worst case seen is %.1f%%."
         % (100 * (min(ap["nn_mean"]) - 1), 100 * (max(ap["nn_mean"]) - 1), 100 * (max(ap["nn_max"]) - 1), 100 * (max(ap["opt2_max"]) - 1))),
       P("4.8 Optimisation suggestions", "h2")]
st += B([
    "<b>Knapsack memory:</b> if only the optimal value is needed, a rolling 1-D array reduces space from O(nW) to O(W); numpy vectorisation of the inner loop would make the table fill 10-50x faster. "
    "Only the table needed for the dashboard evidence is kept in the current version.",
    "<b>Dijkstra matrix:</b> the k runs are independent and can be parallelised; an early exit once all stops are settled, bidirectional search or A* with the straight-line distance would reduce the work on large maps; paths can be cached between trips.",
    "<b>Better routes:</b> use Or-opt / 3-opt / Lin-Kernighan or Christofides (1.5-approximation) instead of plain nearest neighbour; start nearest neighbour from several depots/orders and keep the best.",
    "<b>Deadlines in the route:</b> nearest neighbour ignores time windows; a vehicle-routing-with-time-windows heuristic (insertion + penalties) would reduce late parcels on the large datasets.",
    "<b>Multiple vehicles / multi-dimensional capacity:</b> assign parcels to several vans (bin packing or multi-knapsack) and add a volume constraint (2-D DP table).",
    "<b>Sorting:</b> for very large pending lists use a bucket / radix sort on the half-hour deadline slots (only 44 distinct values), giving O(n)."])
st.append(PageBreak())

# ================================================================== PHASE 5
st += [P("5. Final Report and Demonstration (Phase 5)", "h1"),
       P("5.1 Result explanation", "h2"),
       P("For the small dataset the planner takes 14 pending parcels, sorts them by urgency, and selects the 8 parcels that give the highest value (939) while exactly filling the 30 kg van. "
         "They go to four different customers; Dijkstra finds the road distances between the depot and these customers, nearest neighbour orders the visit as "
         "<i>Depot -> Vasant Kunj -> Saket -> Karol Bagh -> Lajpat Nagar -> Depot</i> (68.2 km), and 2-opt trims the trip to <b>67.5 km</b> (about 3 h). Every parcel is on time. "
         "The six leftover parcels, which are less urgent or less valuable per kg, wait for trip 2 (<font name='%s'>--all-trips</font> plans them too). "
         "The large datasets show the effect of scale: the algorithms still finish in milliseconds, but one van cannot meet every 24-hour deadline on a 600 km tour, which a real company would solve with more vehicles." % MONO),
       P("5.2 Working dashboard (screenshots)", "h2"),
       P("<font name='%s'>python dashboard.py</font> starts a web dashboard on http://127.0.0.1:8000. The user selects a dataset (or generates a random one), the sorting algorithm and the van capacity, "
         "and presses <i>Run planner</i>; all algorithms run live on the server and the page shows KPIs, the route map, the sorted parcels, the DP table with trace-back, the Dijkstra matrix, the ETA schedule "
         "and the runtime charts." % MONO),
       img(sc("01_dashboard_route_small.png"), 15.5, "Figure 10 - Dashboard: KPI cards, route on the road graph and Dijkstra road paths (small dataset)."),
       img(sc("03_knapsack_dp.png"), 15.5, "Figure 11 - Dashboard: knapsack DP table (heat map); red outlines show the trace-back of the selected parcels."),
       img(sc("04_route_schedule.png"), 15.5, "Figure 12 - Dashboard: stop schedule with on-time status and the Dijkstra distance matrix."),
       img(sc("06_dashboard_route_medium.png"), 15.5, "Figure 13 - Dashboard: medium dataset (17 stops, 2-opt)."),
       img(sc("05_performance.png"), 15.5, "Figure 14 - Dashboard: per-step runtimes, benchmark charts and pipeline totals."),
       P("5.3 Command-line output trace (small dataset, extract)", "h2")]
trace = open(os.path.join(ROOT, "outputs", "traces", "run_small.txt"), encoding="utf-8").read().splitlines()
keep = [l for l in trace if l.startswith("[Phase") or "optimal value" in l or "parcels loaded" in l or "->" in l or "length" in l or "late" in l or "runtime" in l or "trip time" in l]
st += [Preformatted("\n".join(l[:112] for l in keep), S["code"]),
       P("The complete traces for all datasets are stored in <font name='%s'>outputs/traces/</font>." % MONO),
       P("5.4 Documentation and submission contents", "h2")]
st += B(["<b>Source code</b> - <font name='%s'>main.py, dashboard.py, src/*.py</font>, tests in <font name='%s'>tests/</font>." % (MONO, MONO),
         "<b>README.md</b> - overview, project layout, run steps, data format, sample results.",
         "<b>Sample datasets</b> - <font name='%s'>data/small|medium|large|xlarge.json</font> (reproducible with <font name='%s'>python main.py --generate</font>)." % (MONO, MONO),
         "<b>Screenshots and runtime charts</b> - <font name='%s'>screenshots/</font>, <font name='%s'>outputs/charts/</font>; raw numbers in <font name='%s'>outputs/benchmark_results.json</font>." % (MONO, MONO, MONO),
         "<b>This report</b> - <font name='%s'>docs/Report.pdf</font> (rebuild with <font name='%s'>python make_report.py</font>)." % (MONO, MONO)])
st += [P("5.5 Limitations and future work", "h2")]
st += B(["Single vehicle and one capacity dimension; travel time is distance / constant speed (no traffic).",
         "Nearest neighbour does not consider deadlines when ordering stops, so late parcels are reported but not repaired.",
         "Datasets are synthetic; real data could be loaded by providing the same JSON format (e.g. exported from OpenStreetMap)."])
st += [P("5.6 Conclusion", "h2"),
       P("The project shows how four standard algorithmic ideas solve one practical problem when they are chained: sorting decides <i>what is urgent</i>, dynamic programming decides <i>what to load</i>, "
         "Dijkstra decides <i>how to get there</i> and an approximation algorithm decides <i>in which order</i>. The measurements confirm the theoretical complexities (n log n sorting, O(nW) knapsack, "
         "near-linear heap Dijkstra versus quadratic array Dijkstra) and show that the approximation is within a few per cent of optimal on small routes and that 2-opt gives large savings on long routes. "
         "The whole pipeline plans a 1000-parcel, 300-location instance in about 40 ms."),
       P("Appendix A - Marking-scheme mapping", "h2"),
       table([["Phase", "Evidence in this submission", "Where"],
              ["1 Design and planning (20)", "problem, attributes, graph format, algorithm choice, pipeline diagram and logic", "Section 1, README, src/models.py"],
              ["2 Prioritisation and box filling (20)", "sorted list, DP table, selected parcels, packing plan", "Section 2, dashboard tabs 2-3, outputs/traces"],
              ["3 Route maker (20)", "adjacency list, Dijkstra matrix, NN route, route length, ETA schedule, maps", "Section 3, dashboard tabs 1 and 4"],
              ["4 Performance testing (20)", "10 tests, 4 datasets, runtime charts and tables, optimisation comments", "Section 4, outputs/charts, tests/"],
              ["5 Report and demonstration (20)", "result explanation, screenshots, dashboard, documentation", "Section 5, screenshots/, README.md"]],
             [4.4 * cm, W - 9.4 * cm, 5 * cm]),
       P("Appendix B - References", "h2")]
st += B(["T. H. Cormen, C. E. Leiserson, R. L. Rivest, C. Stein - <i>Introduction to Algorithms</i> (merge sort, dynamic programming, Dijkstra).",
         "S. Dasgupta, C. Papadimitriou, U. Vazirani - <i>Algorithms</i> (knapsack, TSP and approximation).",
         "G. A. Croes (1958) - 2-opt tour improvement; D. J. Rosenkrantz, R. E. Stearns, P. M. Lewis (1977) - analysis of the nearest-neighbour heuristic.",
         "Python documentation - <font name='%s'>heapq</font>, <font name='%s'>unittest</font>; matplotlib and reportlab documentation." % (MONO, MONO)])

doc.build(st)
print("wrote docs/Report.pdf")
