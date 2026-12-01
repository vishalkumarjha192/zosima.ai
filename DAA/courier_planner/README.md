# 🚚 Smart Courier Planner — DAA Capstone

**Design & Analysis of Algorithms (ETCCDA302) · Section E**

| | |
|---|---|
| **Name** | Vishal Kumar Jha |
| **Roll no.** | 2501730124 |
| **Instructor** | Ritu Devi |

An integrated Python prototype of an intelligent courier-planning system. Given a list of parcels and
delivery points on a road network, it **prioritises** the parcels, **chooses the best set** to load into
one van, finds the **shortest road paths** between the delivery points and builds an **ordered delivery
route**. It also measures the runtime of every step and ships with a **web dashboard**.

| Step | Problem | Algorithm | Complexity |
|---|---|---|---|
| Phase 2a | Which parcel first? | **Merge sort** on (deadline ↑, priority ↓) — also quick, heap, insertion, Timsort for comparison | O(n log n) |
| Phase 2b | Which parcels fit in the van? | **0/1 knapsack, Dynamic Programming** (table + trace-back) | O(n·W) |
| Phase 3a | Shortest road path between stops | **Dijkstra** (binary heap; O(V²) array version for comparison) | O((V+E) log V) per run |
| Phase 3b | In which order to visit the stops? | **Nearest-neighbour TSP approximation** (+ optional **2-opt**) | O(k²) |

![pipeline](outputs/charts/pipeline_design.png)

## Project layout

```
courier_planner/
├── main.py                  CLI: demo run, dataset generation, benchmarks
├── dashboard.py             Web dashboard server (stdlib only) + static export
├── demo.py                  demo file
├── dashboard/
│   ├── index.html           Dashboard front-end (live mode)
│   └── dashboard_static.html  Offline snapshot - just double-click it
├── src/
│   ├── models.py            Parcel, Graph, Dataset (data design / JSON format)
│   ├── generator.py         Random road network + parcel generator
│   ├── sorting.py           merge / quick / heap / insertion sort
│   ├── knapsack.py          DP knapsack (+ greedy and brute force for checking)
│   ├── graph.py             Dijkstra (heap + array), Bellman-Ford (test oracle)
│   ├── tsp.py               distance matrix, nearest neighbour, 2-opt, brute force
│   ├── planner.py           integrated pipeline (one trip / many trips)
│   └── benchmark.py         runtime study, charts, route maps
├── data/                    small / medium / large / xlarge sample datasets (JSON)
├── tests/test_algorithms.py 10 correctness tests
├── outputs/                 benchmark_results.json, charts/, traces/ (sample run outputs)
├── screenshots/             dashboard screenshots
└── docs/Report.pdf          final project report
```

## How to run

Requires **Python 3.9+**. The algorithms and the dashboard need nothing but the standard library.

```bash
pip install -r requirements.txt          # only for charts / report (matplotlib, reportlab)

python main.py                           # demo on the small dataset, prints the full trace
python main.py --dataset data/medium.json --two-opt
python main.py --dataset data/large.json --all-trips       # keep planning trips until all parcels are delivered
python main.py --sorter quick --capacity 40                # change algorithm / capacity
python main.py --benchmark               # runtime study  -> outputs/benchmark_results.json + outputs/charts/*.png
python main.py --generate                # re-create the sample datasets

python -m unittest discover -s tests -v  # correctness tests

python dashboard.py                      # open http://127.0.0.1:8000
python dashboard.py --export             # rebuild dashboard/dashboard_static.html
```

### Dashboard

`python dashboard.py` → open <http://127.0.0.1:8000>. You can pick a dataset (or generate a random one),
change the sorting algorithm and van capacity, toggle 2-opt / multi-trip planning and press **Run planner**.
Tabs: **Route map**, **Parcels & sorting**, **Knapsack DP** (heat-map table with trace-back), **Route & schedule**
(ETA vs. deadline, Dijkstra distance matrix) and **Performance** (per-step runtimes + benchmark charts).
No server? Double-click `dashboard/dashboard_static.html` for a read-only snapshot of the four sample datasets.

## Data format

```jsonc
{ "name": "small", "capacity": 30, "speed_kmph": 25, "service_min": 5, "depot": 0,
  "graph":   { "nodes": [{"id":0,"name":"Central Depot","x":15,"y":15}, ...],
               "edges": [[u, v, road_km], ...] },          // undirected, weighted
  "parcels": [{"id":1,"dest":2,"weight":5,"priority":5,"deadline":16.5,"value":131}, ...] }
```
Parcel value (used by the knapsack) = `20 × priority + max(0, 48 − deadline)`.

## Sample result (small dataset, `python main.py --two-opt`)

* 14 parcels, 30 kg van → DP loads **8 parcels (30/30 kg), value 939** (greedy heuristic only reaches 866)
* Route: Central Depot → Vasant Kunj → Saket → Karol Bagh → Lajpat Nagar → Central Depot, **67.5 km**
  (nearest neighbour 68.2 km, 2-opt 67.5 km), ≈ 3.0 h, **0 late parcels**

Runtime of the whole pipeline (median of 5 runs): small 0.09 ms · medium 0.69 ms · large 6.1 ms · xlarge (1000 parcels, 300 nodes) 37 ms.
Full tables, charts and discussion are in `docs/Report.pdf`.

## Notes / limitations
* One vehicle, one weight constraint; extra trips are planned greedily trip-by-trip (`--all-trips`).
* Nearest neighbour ignores deadlines when ordering stops; late parcels are reported, not repaired
  (future work: time-window-aware routing). The *large* and *xlarge* datasets are scale tests, so many deadlines are missed there.
* All algorithms are written from scratch (only `heapq` and `sorted` are used where stated).
