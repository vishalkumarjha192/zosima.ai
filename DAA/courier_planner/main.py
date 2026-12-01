#!/usr/bin/env python3
"""Smart Courier Planner - DAA Capstone (command-line entry point).

Examples
--------
  python main.py                              # run the small demo dataset and print a full trace
  python main.py --dataset data/medium.json --two-opt
  python main.py --dataset data/large.json --all-trips
  python main.py --generate                   # (re)create the sample datasets in data/
  python main.py --benchmark                  # runtime study + charts in outputs/
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from src.models import Dataset                      # noqa: E402
from src.generator import make_dataset              # noqa: E402
from src.planner import plan_trips                  # noqa: E402
from src import benchmark                           # noqa: E402

SPECS = [("small", 9, 14, 30, 11, 30), ("medium", 30, 60, 60, 22, 40),
         ("large", 100, 300, 120, 33, 70), ("xlarge", 300, 1000, 200, 44, 120)]


def generate(data_dir):
    os.makedirs(data_dir, exist_ok=True)
    for name, n_nodes, n_parcels, cap, seed, area in SPECS:
        ds = make_dataset(name, n_nodes, n_parcels, cap, seed, area)
        ds.save(os.path.join(data_dir, f"{name}.json"))
        print(f"  wrote data/{name}.json  ({n_nodes} nodes, {ds.graph.edge_count} edges, {n_parcels} parcels, capacity {cap} kg)")


def print_trace(ds, trips, pending, show_dp=True):
    g = ds.graph
    line = "=" * 78
    print(line)
    print(f" SMART COURIER PLANNER   dataset={ds.name}   parcels={len(ds.parcels)}   "
          f"nodes={g.n}  edges={g.edge_count}   capacity={ds.capacity} kg")
    print(line)
    for r in trips:
        print(f"\n########  TRIP {r['trip_no']}  ({r['n_pending']} parcels pending)  ########")
        print(f"\n[Phase 2a] Sorted by deadline, then priority ({r['sorter']} sort) - first 10 of {len(r['sorted_ids'])}:")
        byid = {p.id: p for p in ds.parcels}
        print("   rank  parcel  dest              kg  prio  deadline  value")
        for rank, pid in enumerate(r["sorted_ids"][:10], 1):
            p = byid[pid]
            print(f"   {rank:>4}  P{p.id:<5}  {g.names[p.dest][:16]:<16}  {p.weight:>2}   {p.priority}    {p.deadline:>5}h    {p.value:>4}")
        print(f"\n[Phase 2b] 0/1 knapsack DP  (capacity {r['capacity']} kg)")
        if show_dp and "dp_table" in r and len(r["dp_table"]) <= 20:
            items, dp, cap = r["dp_items"], r["dp_table"], r["capacity"]
            cols = list(range(0, cap + 1, 5)) + ([cap] if cap % 5 else [])
            print("   DP table dp[i][c] (every 5th capacity column):")
            print("   item         " + " ".join(f"{c:>5}" for c in cols))
            for i, row in enumerate(dp):
                tag = "-" if i == 0 else f"P{items[i-1]['id']}(w{items[i-1]['w']},v{items[i-1]['v']})"
                print(f"   {tag:<12} " + " ".join(f"{row[c]:>5}" for c in cols))
        print(f"   -> optimal value {r['total_value']}  (greedy heuristic would give {r['greedy_value']})")
        print(f"   -> {len(r['selected'])} parcels loaded, {r['weight_used']}/{r['capacity']} kg: "
              + ", ".join(f"P{p['id']}" for p in r["selected"]))
        print(f"\n[Phase 3a] Dijkstra shortest-path distance matrix between {len(r['stops'])} stops (km):")
        if len(r["stops"]) <= 10:
            print("   " + " " * 20 + " ".join(f"{s['idx']:>6}" for s in r["stops"]))
            for s, row in zip(r["stops"], r["matrix"]):
                print(f"   {s['idx']:>2} {s['name'][:17]:<17}  " + " ".join(f"{x:>6.1f}" for x in row))
        else:
            print(f"   ({len(r['stops'])} x {len(r['stops'])} matrix computed - omitted for brevity)")
        print(f"\n[Phase 3b] Nearest-neighbour route{' + 2-opt' if r['two_opt'] else ''}:")
        names = [g.names[n] for n in r["route_nodes"]]
        print("   " + " -> ".join(names if len(names) <= 12 else names[:10] + ["...", names[-1]]))
        print(f"   nearest-neighbour length : {r['nn_length']} km")
        if r["two_opt"]:
            print(f"   after 2-opt              : {r['route_length']} km")
        print(f"   estimated trip time      : {r['total_time_h']} h  (speed {ds.speed_kmph} km/h, {ds.service_min} min per stop)")
        print(f"   parcels delivered late   : {r['late_count']} of {len(r['deliveries'])}")
        if len(r["schedule"]) <= 12:
            print("   stop schedule:")
            for s in r["schedule"]:
                print(f"     +{s['leg_km']:>5} km  arrive {s['arrive_h']:>5}h  {s['name']:<20} parcels {s['parcels']}")
        print("\n   runtime (ms): " + ", ".join(f"{k}={v}" for k, v in r["timings_ms"].items()))
    if pending:
        print(f"\n{len(pending)} parcels still waiting for a later trip.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", default=os.path.join(ROOT, "data", "small.json"))
    ap.add_argument("--sorter", default="merge", choices=["merge", "quick", "heap", "insertion", "timsort"])
    ap.add_argument("--capacity", type=int, help="override vehicle capacity (kg)")
    ap.add_argument("--two-opt", action="store_true", help="improve the route with 2-opt")
    ap.add_argument("--all-trips", action="store_true", help="keep planning trips until all parcels are delivered")
    ap.add_argument("--generate", action="store_true", help="regenerate sample datasets")
    ap.add_argument("--benchmark", action="store_true", help="run runtime benchmarks and make charts")
    ap.add_argument("--no-plot", action="store_true", help="do not write route-map PNGs")
    a = ap.parse_args()

    if a.generate:
        generate(os.path.join(ROOT, "data"))
        return
    out = os.path.join(ROOT, "outputs")
    if a.benchmark:
        print("Running benchmarks (about a minute) ...")
        res = benchmark.run_all(os.path.join(ROOT, "data"))
        benchmark.save(res, out)
        benchmark.make_charts(res, os.path.join(out, "charts"))
        print("Saved outputs/benchmark_results.json and outputs/charts/*.png")
        for n, r in res["pipeline"].items():
            print(f"  {n:<7} parcels={r['parcels']:<5} total={r['total_ms']:>8.2f} ms  {r['timings_ms']}")
        return

    ds = Dataset.load(a.dataset)
    if a.capacity:
        ds.capacity = a.capacity
    trips, pending = plan_trips(ds, max_trips=10**6 if a.all_trips else 1,
                                sorter=a.sorter, use_2opt=a.two_opt)
    print_trace(ds, trips, pending)
    if not a.no_plot:
        os.makedirs(os.path.join(out, "charts"), exist_ok=True)
        p = os.path.join(out, "charts", f"route_{ds.name}.png")
        benchmark.draw_route(ds, trips[0], p)
        print(f"\nRoute map saved: {os.path.relpath(p, ROOT)}")


if __name__ == "__main__":
    main()
