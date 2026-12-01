"""Integrated pipeline: sort -> knapsack -> Dijkstra distance matrix -> nearest-neighbour TSP."""
import time
from .sorting import SORTERS
from .knapsack import knapsack_dp, knapsack_greedy
from .tsp import distance_matrix, nearest_neighbour, two_opt, tour_length, expand_route


def _ms(t0):
    return (time.perf_counter() - t0) * 1000.0


def plan_trip(ds, parcels, sorter="merge", use_2opt=False, keep_dp=True, capacity=None):
    """Plan ONE delivery trip from the given pending parcels."""
    g = ds.graph
    capacity = capacity or ds.capacity
    timings = {}

    # 1. prioritise ------------------------------------------------------------
    t = time.perf_counter()
    ordered = SORTERS[sorter](parcels)
    timings["sorting"] = _ms(t)

    # 2. choose parcels for the van (0/1 knapsack DP) -------------------------------
    t = time.perf_counter()
    best, idx, dp = knapsack_dp(ordered, capacity)
    timings["knapsack_dp"] = _ms(t)
    selected = [ordered[i] for i in idx]
    greedy_value, _ = knapsack_greedy(ordered, capacity)

    # 3. shortest paths between the delivery points (Dijkstra) -----------------
    stops_nodes = [ds.depot]
    for p in selected:
        if p.dest not in stops_nodes:
            stops_nodes.append(p.dest)
    t = time.perf_counter()
    mat, prevs = distance_matrix(g, stops_nodes)
    timings["dijkstra"] = _ms(t)

    # 4. visiting order (nearest-neighbour TSP approximation) ------------------------
    t = time.perf_counter()
    tour = nearest_neighbour(mat, 0)
    timings["nearest_neighbour"] = _ms(t)
    nn_len = tour_length(mat, tour)
    if use_2opt:
        t = time.perf_counter()
        tour = two_opt(mat, tour)
        timings["two_opt"] = _ms(t)
    length = tour_length(mat, tour)
    legs = expand_route(g, stops_nodes, prevs, tour)

    # 5. schedule: ETA at every stop vs. the parcel deadlines ---------------------------
    clock, schedule, deliveries = 0.0, [], []
    for a, b in zip(tour, tour[1:]):
        clock += mat[a][b] / ds.speed_kmph
        node = stops_nodes[b]
        clock += ds.service_min / 60.0
        here = [p for p in selected if p.dest == node]
        schedule.append({"node": node, "name": g.names[node], "arrive_h": round(clock - ds.service_min / 60.0, 2),
                         "leg_km": round(mat[a][b], 1), "parcels": [p.id for p in here]})
        for p in here:
            eta = clock - ds.service_min / 60.0
            deliveries.append({"parcel": p.id, "node": node, "eta_h": round(eta, 2),
                               "deadline_h": p.deadline, "on_time": eta <= p.deadline})
    back_km = mat[tour[-1]][tour[0]]
    total_h = clock + back_km / ds.speed_kmph
    late = sum(1 for d in deliveries if not d["on_time"])

    result = {
        "sorter": sorter, "capacity": capacity, "n_pending": len(parcels),
        "sorted_ids": [p.id for p in ordered],
        "selected": [p.to_dict() for p in selected],
        "total_value": best, "greedy_value": greedy_value,
        "weight_used": sum(p.weight for p in selected),
        "stops": [{"idx": i, "node": n, "name": g.names[n]} for i, n in enumerate(stops_nodes)],
        "matrix": [[round(x, 1) for x in row] for row in mat],
        "tour": tour, "route_nodes": [stops_nodes[i] for i in tour] + [stops_nodes[tour[0]]],
        "legs": legs, "schedule": schedule, "deliveries": deliveries,
        "nn_length": round(nn_len, 2), "route_length": round(length, 2), "two_opt": use_2opt,
        "total_time_h": round(total_h, 2), "late_count": late,
        "timings_ms": {k: round(v, 3) for k, v in timings.items()},
    }
    if keep_dp and len(ordered) * (capacity + 1) <= 40000:
        result["dp_table"] = dp
        result["dp_items"] = [{"id": p.id, "w": p.weight, "v": p.value} for p in ordered]
    return result


def plan_trips(ds, max_trips=1, **kw):
    """Repeat plan_trip until every parcel is delivered or max_trips is reached."""
    pending, trips = list(ds.parcels), []
    while pending and len(trips) < max_trips:
        r = plan_trip(ds, pending, **kw)
        if not r["selected"]:
            break
        done = {p["id"] for p in r["selected"]}
        pending = [p for p in pending if p.id not in done]
        r["trip_no"] = len(trips) + 1
        trips.append(r)
    return trips, pending
