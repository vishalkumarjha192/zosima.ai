from src.models import Dataset
from src.sorting import merge_sort
from src.knapsack import knapsack_dp
from src.tsp import distance_matrix, nearest_neighbour, two_opt, tour_length

ds = Dataset.load("data/small.json")
g = ds.graph

# Phase 2a: sort parcels by deadline, then priority
ordered = merge_sort(ds.parcels)
print("SORTED PARCELS")
for p in ordered:
    print(f"P{p.id:<3} {g.names[p.dest]:<16} {p.weight}kg  prio={p.priority}  deadline={p.deadline}h  value={p.value}")

# Phase 2b: knapsack DP picks the best parcels for the van
best, idx, dp = knapsack_dp(ordered, ds.capacity)
chosen = [ordered[i] for i in idx]
print("\nKNAPSACK")
print("Best value:", best)
print("Loaded:", [f"P{p.id}" for p in chosen], "-", sum(p.weight for p in chosen), "/", ds.capacity, "kg")

# Phase 3a: Dijkstra distance matrix between depot and delivery stops
stops = [ds.depot]
for p in chosen:
    if p.dest not in stops:
        stops.append(p.dest)
mat, prevs = distance_matrix(g, stops)
print("\nDIJKSTRA DISTANCE MATRIX (km)")
for s, row in zip(stops, mat):
    print(f"{g.names[s]:<16}", [round(x, 1) for x in row])

# Phase 3b: nearest-neighbour route, then 2-opt improvement
tour = nearest_neighbour(mat)
print("\nNEAREST NEIGHBOUR")
print(" -> ".join(g.names[stops[i]] for i in tour + [0]))
print("Length:", round(tour_length(mat, tour), 1), "km")

better = two_opt(mat, tour)
print("After 2-opt:", round(tour_length(mat, better), 1), "km")