"""Phase 4 - runtime measurements and charts."""
import json
import os
import statistics
import time

from .generator import make_dataset, make_graph, make_parcels
from .models import Dataset
from .sorting import SORTERS
from .knapsack import knapsack_dp, knapsack_greedy
from .graph import dijkstra, dijkstra_array
from .tsp import distance_matrix, nearest_neighbour, two_opt, tour_length, brute_force_tsp
from .planner import plan_trip


def _time(fn, repeats=3):
    best = float("inf")
    for _ in range(repeats):
        t = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - t)
    return best * 1000.0  # ms


def bench_sorting(sizes, insertion_limit=2000):
    out = {"sizes": sizes, "series": {k: [] for k in SORTERS}}
    for n in sizes:
        ps = make_parcels(n, 50, seed=n)
        for name, fn in SORTERS.items():
            if name == "insertion" and n > insertion_limit:
                out["series"][name].append(None)
            else:
                out["series"][name].append(round(_time(lambda: fn(ps), 2 if n > 1000 else 3), 3))
    return out


def bench_knapsack(ns, caps, fixed_cap=100, fixed_n=200):
    out = {"n_sweep": {"n": ns, "cap": fixed_cap, "dp_ms": [], "greedy_ms": [], "gap_pct": []},
           "cap_sweep": {"cap": caps, "n": fixed_n, "dp_ms": []}}
    for n in ns:
        ps = make_parcels(n, 50, seed=n)
        out["n_sweep"]["dp_ms"].append(round(_time(lambda: knapsack_dp(ps, fixed_cap), 2), 3))
        out["n_sweep"]["greedy_ms"].append(round(_time(lambda: knapsack_greedy(ps, fixed_cap), 2), 3))
        d, g = knapsack_dp(ps, fixed_cap)[0], knapsack_greedy(ps, fixed_cap)[0]
        out["n_sweep"]["gap_pct"].append(round(100.0 * (d - g) / d, 3))
    ps = make_parcels(fixed_n, 50, seed=1)
    for c in caps:
        out["cap_sweep"]["dp_ms"].append(round(_time(lambda: knapsack_dp(ps, c), 2), 3))
    return out


def bench_dijkstra(sizes):
    out = {"sizes": sizes, "heap_ms": [], "array_ms": [], "edges": []}
    for v in sizes:
        g = make_graph(v, max(20, int(v ** 0.5 * 7)), seed=v)
        out["edges"].append(g.edge_count)
        out["heap_ms"].append(round(_time(lambda: dijkstra(g, 0), 3), 3))
        out["array_ms"].append(round(_time(lambda: dijkstra_array(g, 0), 3), 3))
    return out


def bench_tsp(stop_counts, graph_nodes=400):
    g = make_graph(graph_nodes, 80, seed=5)
    out = {"stops": stop_counts, "matrix_ms": [], "nn_ms": [], "two_opt_ms": [],
           "nn_len": [], "two_opt_len": [], "improve_pct": []}
    for k in stop_counts:
        stops = list(range(k))
        t = time.perf_counter()
        mat, _ = distance_matrix(g, stops)
        out["matrix_ms"].append(round((time.perf_counter() - t) * 1000, 3))
        out["nn_ms"].append(round(_time(lambda: nearest_neighbour(mat), 3), 3))
        tour = nearest_neighbour(mat)
        t = time.perf_counter()
        t2 = two_opt(mat, tour)
        out["two_opt_ms"].append(round((time.perf_counter() - t) * 1000, 3))
        a, b = tour_length(mat, tour), tour_length(mat, t2)
        out["nn_len"].append(round(a, 1)); out["two_opt_len"].append(round(b, 1))
        out["improve_pct"].append(round(100 * (a - b) / a, 2))
    return out


def bench_approx(k_values=(5, 6, 7, 8, 9), trials=25):
    """Approximation quality: nearest-neighbour (and +2-opt) vs. the true optimum."""
    out = {"k": list(k_values), "nn_mean": [], "nn_max": [], "opt2_mean": [], "opt2_max": []}
    for k in k_values:
        r1, r2 = [], []
        for s in range(trials):
            g = make_graph(40, 40, seed=1000 + s)
            mat, _ = distance_matrix(g, list(range(0, 40, 40 // k))[:k])
            opt, _ = brute_force_tsp(mat)
            t = nearest_neighbour(mat)
            r1.append(tour_length(mat, t) / opt)
            r2.append(tour_length(mat, two_opt(mat, t)) / opt)
        out["nn_mean"].append(round(statistics.mean(r1), 4)); out["nn_max"].append(round(max(r1), 4))
        out["opt2_mean"].append(round(statistics.mean(r2), 4)); out["opt2_max"].append(round(max(r2), 4))
    return out


def bench_pipeline(data_dir):
    out = {}
    for name in ("small", "medium", "large", "xlarge"):
        path = os.path.join(data_dir, f"{name}.json")
        if not os.path.exists(path):
            continue
        ds = Dataset.load(path)
        runs = [plan_trip(ds, ds.parcels, use_2opt=True, keep_dp=False) for _ in range(5)]
        keys = runs[0]["timings_ms"].keys()
        out[name] = {
            "parcels": len(ds.parcels), "nodes": ds.graph.n, "edges": ds.graph.edge_count,
            "selected": len(runs[0]["selected"]), "stops": len(runs[0]["stops"]),
            "timings_ms": {k: round(statistics.median(r["timings_ms"][k] for r in runs), 3) for k in keys},
            "route_nn": runs[0]["nn_length"], "route_2opt": runs[0]["route_length"],
            "value_dp": runs[0]["total_value"], "value_greedy": runs[0]["greedy_value"],
        }
        out[name]["total_ms"] = round(sum(out[name]["timings_ms"].values()), 3)
    return out


def run_all(data_dir, quick=False):
    if quick:
        return {
            "sorting": bench_sorting([100, 300, 1000], 1000),
            "knapsack": bench_knapsack([50, 100, 200], [50, 100, 200]),
            "dijkstra": bench_dijkstra([50, 100, 200, 400]),
            "tsp": bench_tsp([10, 25, 50, 100]),
            "approx": bench_approx((5, 6, 7), 8),
            "pipeline": bench_pipeline(data_dir),
        }
    return {
        "sorting": bench_sorting([100, 250, 500, 1000, 2000, 4000, 8000]),
        "knapsack": bench_knapsack([50, 100, 200, 400, 800], [50, 100, 200, 400, 800]),
        "dijkstra": bench_dijkstra([50, 100, 200, 400, 800, 1600]),
        "tsp": bench_tsp([10, 25, 50, 100, 150, 200]),
        "approx": bench_approx(),
        "pipeline": bench_pipeline(data_dir),
    }


# ---------------------------------------------------------------- charts
def make_charts(res, out_dir):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    os.makedirs(out_dir, exist_ok=True)
    plt.rcParams.update({"font.size": 10, "axes.grid": True, "grid.alpha": 0.3,
                         "axes.spines.top": False, "axes.spines.right": False})
    colors = {"merge": "#2563eb", "quick": "#16a34a", "heap": "#d97706", "insertion": "#dc2626", "timsort": "#7c3aed"}

    s = res["sorting"]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    for name, vals in s["series"].items():
        xs = [n for n, v in zip(s["sizes"], vals) if v is not None]
        ys = [v for v in vals if v is not None]
        ax.plot(xs, ys, marker="o", label={"timsort": "Python sorted (Timsort)"}.get(name, name + " sort"), color=colors[name])
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("number of parcels (n)"); ax.set_ylabel("runtime (ms)")
    ax.set_title("Sorting runtime vs. input size"); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(out_dir, "sorting_runtime.png"), dpi=160); plt.close(fig)

    k = res["knapsack"]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.8))
    axs[0].plot(k["n_sweep"]["n"], k["n_sweep"]["dp_ms"], "o-", color="#2563eb", label="DP  O(nW)")
    axs[0].plot(k["n_sweep"]["n"], k["n_sweep"]["greedy_ms"], "s-", color="#d97706", label="greedy  O(n log n)")
    axs[0].set_xlabel(f"parcels n  (capacity W = {k['n_sweep']['cap']})"); axs[0].set_ylabel("runtime (ms)")
    axs[0].set_title("Knapsack: growth in n"); axs[0].legend()
    axs[1].plot(k["cap_sweep"]["cap"], k["cap_sweep"]["dp_ms"], "o-", color="#2563eb")
    axs[1].set_xlabel(f"capacity W (kg)  (n = {k['cap_sweep']['n']})"); axs[1].set_ylabel("runtime (ms)")
    axs[1].set_title("Knapsack DP: growth in W")
    fig.tight_layout(); fig.savefig(os.path.join(out_dir, "knapsack_runtime.png"), dpi=160); plt.close(fig)

    d = res["dijkstra"]
    fig, ax = plt.subplots(figsize=(7, 4.2))
    ax.plot(d["sizes"], d["heap_ms"], "o-", color="#2563eb", label="binary heap  O((V+E) log V)")
    ax.plot(d["sizes"], d["array_ms"], "s-", color="#dc2626", label="array scan  O(V^2)")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("graph nodes V"); ax.set_ylabel("runtime of one run (ms)")
    ax.set_title("Dijkstra: heap vs. array implementation"); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(out_dir, "dijkstra_runtime.png"), dpi=160); plt.close(fig)

    t = res["tsp"]
    fig, axs = plt.subplots(1, 2, figsize=(9, 3.8))
    axs[0].plot(t["stops"], t["matrix_ms"], "o-", color="#7c3aed", label="distance matrix (k x Dijkstra)")
    axs[0].plot(t["stops"], t["two_opt_ms"], "s-", color="#dc2626", label="2-opt")
    axs[0].plot(t["stops"], t["nn_ms"], "^-", color="#16a34a", label="nearest neighbour")
    axs[0].set_yscale("log"); axs[0].set_xlabel("delivery stops k"); axs[0].set_ylabel("runtime (ms)")
    axs[0].set_title("Route-planning runtime"); axs[0].legend(fontsize=8)
    axs[1].plot(t["stops"], t["nn_len"], "o-", color="#2563eb", label="nearest neighbour")
    axs[1].plot(t["stops"], t["two_opt_len"], "s-", color="#16a34a", label="NN + 2-opt")
    axs[1].set_xlabel("delivery stops k"); axs[1].set_ylabel("tour length (km)")
    axs[1].set_title("Route length"); axs[1].legend()
    fig.tight_layout(); fig.savefig(os.path.join(out_dir, "tsp_runtime.png"), dpi=160); plt.close(fig)

    a = res["approx"]
    fig, ax = plt.subplots(figsize=(7, 4.0))
    ax.plot(a["k"], a["nn_mean"], "o-", color="#2563eb", label="NN mean ratio")
    ax.plot(a["k"], a["nn_max"], "o--", color="#2563eb", alpha=.6, label="NN worst ratio")
    ax.plot(a["k"], a["opt2_mean"], "s-", color="#16a34a", label="NN+2-opt mean ratio")
    ax.plot(a["k"], a["opt2_max"], "s--", color="#16a34a", alpha=.6, label="NN+2-opt worst ratio")
    ax.axhline(1.0, color="k", lw=.8)
    ax.set_xlabel("delivery stops (incl. depot)"); ax.set_ylabel("tour length / optimal length")
    ax.set_title("Approximation quality vs. brute-force optimum"); ax.legend(fontsize=8)
    fig.tight_layout(); fig.savefig(os.path.join(out_dir, "approximation_ratio.png"), dpi=160); plt.close(fig)

    p = res["pipeline"]
    stages = ["sorting", "knapsack_dp", "dijkstra", "nearest_neighbour", "two_opt"]
    labels = ["Sorting (merge)", "Knapsack DP", "Dijkstra matrix", "Nearest neighbour", "2-opt"]
    cols = ["#2563eb", "#16a34a", "#d97706", "#7c3aed", "#dc2626"]
    names = list(p.keys())
    fig, ax = plt.subplots(figsize=(8, 4.2))
    bottom = [0] * len(names)
    for st, lb, c in zip(stages, labels, cols):
        vals = [p[n]["timings_ms"].get(st, 0) for n in names]
        ax.bar([f"{n}\n({p[n]['parcels']} parcels)" for n in names], vals, bottom=bottom, label=lb, color=c)
        bottom = [b + v for b, v in zip(bottom, vals)]
    ax.set_ylabel("runtime (ms)"); ax.set_title("Pipeline stage runtime by dataset size"); ax.legend()
    fig.tight_layout(); fig.savefig(os.path.join(out_dir, "pipeline_breakdown.png"), dpi=160); plt.close(fig)


def draw_route(ds, result, path, title=None):
    """Static route map (matplotlib) for the report / README."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    g = ds.graph
    fig, ax = plt.subplots(figsize=(7.2, 6))
    for u, v, w in g.edges():
        ax.plot([g.coords[u][0], g.coords[v][0]], [g.coords[u][1], g.coords[v][1]], color="#cbd5e1", lw=.8, zorder=1)
    for leg in result["legs"]:
        pts = [g.coords[n] for n in leg["path"]]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color="#2563eb", lw=2.4, zorder=3)
    ax.scatter([c[0] for c in g.coords], [c[1] for c in g.coords], s=14, color="#94a3b8", zorder=2)
    stop_nodes = [s["node"] for s in result["stops"]]
    order = {}
    for i, n in enumerate(result["route_nodes"][:-1]):
        order[n] = i
    for n in stop_nodes:
        x, y = g.coords[n]
        if n == ds.depot:
            ax.scatter([x], [y], s=150, marker="s", color="#dc2626", zorder=5)
            ax.annotate("DEPOT", (x, y), textcoords="offset points", xytext=(8, 8), fontsize=9, color="#dc2626", weight="bold")
        else:
            ax.scatter([x], [y], s=95, color="#16a34a", zorder=4, edgecolor="white")
            if len(stop_nodes) <= 30:
                ax.annotate(str(order[n]), (x, y), ha="center", va="center", fontsize=7, color="white", zorder=6, weight="bold")
    ax.set_aspect("equal"); ax.set_xlabel("x (km)"); ax.set_ylabel("y (km)")
    ax.set_title(title or f"Delivery route - {ds.name}: {result['route_length']} km, {len(result['stops'])-1} stops")
    fig.tight_layout(); fig.savefig(path, dpi=160); plt.close(fig)


def save(res, out_dir):
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "benchmark_results.json"), "w") as f:
        json.dump(res, f, indent=1)
