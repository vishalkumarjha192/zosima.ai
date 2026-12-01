"""Phase 3b - Delivery route: nearest-neighbour TSP approximation (+ optional 2-opt)."""
from itertools import permutations
from .graph import dijkstra, path_to


def distance_matrix(g, stops):
    """Shortest distances between all stops: one Dijkstra run per stop.
    Returns (matrix, prevs); prevs[i] is the predecessor array of the run from stops[i]."""
    k = len(stops)
    mat = [[0.0] * k for _ in range(k)]
    prevs = []
    for i, s in enumerate(stops):
        dist, prev = dijkstra(g, s)
        prevs.append(prev)
        for j, t in enumerate(stops):
            mat[i][j] = dist[t]
    return mat, prevs


def nearest_neighbour(mat, start=0):
    """Greedy: always drive to the closest unvisited stop.  O(k^2)."""
    k = len(mat)
    tour, seen = [start], [False] * k
    seen[start] = True
    for _ in range(k - 1):
        cur = tour[-1]
        nxt, best = -1, float("inf")
        for j in range(k):
            if not seen[j] and mat[cur][j] < best:
                nxt, best = j, mat[cur][j]
        seen[nxt] = True
        tour.append(nxt)
    return tour


def tour_length(mat, tour, closed=True):
    total = sum(mat[tour[i]][tour[i + 1]] for i in range(len(tour) - 1))
    if closed and len(tour) > 1:
        total += mat[tour[-1]][tour[0]]
    return total


def two_opt(mat, tour):
    """Local-search improvement: reverse segments while that shortens the closed tour."""
    tour = tour[:]
    n = len(tour)
    improved = True
    while improved:
        improved = False
        for i in range(1, n - 1):
            for j in range(i + 1, n):
                a, b = tour[i - 1], tour[i]
                c, d = tour[j], tour[(j + 1) % n]
                if mat[a][c] + mat[b][d] < mat[a][b] + mat[c][d] - 1e-9:
                    tour[i:j + 1] = reversed(tour[i:j + 1])
                    improved = True
    return tour


def brute_force_tsp(mat):
    """Optimal tour by trying all permutations (tests / approximation-ratio study, k <= 9)."""
    best, best_t = float("inf"), None
    for perm in permutations(range(1, len(mat))):
        t = [0, *perm]
        L = tour_length(mat, t)
        if L < best:
            best, best_t = L, t
    return best, best_t


def expand_route(g, stops, prevs, tour):
    """Turn the stop order into full node-by-node road paths (closed tour back to the depot)."""
    legs = []
    order = tour + [tour[0]]
    for a, b in zip(order, order[1:]):
        legs.append({"from": stops[a], "to": stops[b], "path": path_to(prevs[a], stops[a], stops[b])})
    return legs
