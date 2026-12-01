"""Phase 3a - Shortest paths on the customer / road graph."""
import heapq

INF = float("inf")


def dijkstra(g, src, target=None):
    """Binary-heap Dijkstra.  O((V + E) log V).  Returns (dist, prev)."""
    dist = [INF] * g.n
    prev = [-1] * g.n
    dist[src] = 0.0
    pq = [(0.0, src)]
    while pq:
        d, u = heapq.heappop(pq)
        if d > dist[u]:
            continue
        if u == target:
            break
        for v, w in g.adj[u]:
            nd = d + w
            if nd < dist[v]:
                dist[v] = nd
                prev[v] = u
                heapq.heappush(pq, (nd, v))
    return dist, prev


def dijkstra_array(g, src):
    """Classic O(V^2) Dijkstra (linear scan for the minimum) - for runtime comparison."""
    dist = [INF] * g.n
    prev = [-1] * g.n
    done = [False] * g.n
    dist[src] = 0.0
    for _ in range(g.n):
        u, best = -1, INF
        for i in range(g.n):
            if not done[i] and dist[i] < best:
                u, best = i, dist[i]
        if u == -1:
            break
        done[u] = True
        for v, w in g.adj[u]:
            if dist[u] + w < dist[v]:
                dist[v] = dist[u] + w
                prev[v] = u
    return dist, prev


def bellman_ford(g, src):
    """Reference implementation used only to verify Dijkstra in the tests."""
    dist = [INF] * g.n
    dist[src] = 0.0
    for _ in range(g.n - 1):
        changed = False
        for u in range(g.n):
            if dist[u] == INF:
                continue
            for v, w in g.adj[u]:
                if dist[u] + w < dist[v]:
                    dist[v] = dist[u] + w
                    changed = True
        if not changed:
            break
    return dist


def path_to(prev, src, dst):
    path = [dst]
    while path[-1] != src:
        if prev[path[-1]] == -1:
            return []
        path.append(prev[path[-1]])
    return path[::-1]
