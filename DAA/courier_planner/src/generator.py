"""Synthetic dataset generator (road network + parcels)."""
import math
import random
from .models import Graph, Parcel, Dataset

LOCATIONS = [
    "Central Depot", "Connaught Place", "Karol Bagh", "Lajpat Nagar", "Saket", "Dwarka",
    "Rohini", "Janakpuri", "Vasant Kunj", "Nehru Place", "Hauz Khas", "Chandni Chowk",
    "Pitampura", "Mayur Vihar", "Preet Vihar", "Rajouri Garden", "Greater Kailash", "Okhla",
    "Kalkaji", "Paschim Vihar", "Shahdara", "Model Town", "Defence Colony", "Munirka",
    "Patel Nagar", "Laxmi Nagar", "Tilak Nagar", "Green Park", "Malviya Nagar", "Sarojini Nagar",
    "Dilshad Garden", "Vikaspuri", "Narela", "Badarpur", "Najafgarh", "Mehrauli",
    "Kashmere Gate", "Civil Lines", "Jangpura", "Moti Nagar",
]


def _components(g):
    comp = [-1] * g.n
    c = 0
    for s in range(g.n):
        if comp[s] != -1:
            continue
        stack = [s]
        comp[s] = c
        while stack:
            u = stack.pop()
            for v, _ in g.adj[u]:
                if comp[v] == -1:
                    comp[v] = c
                    stack.append(v)
        c += 1
    return comp, c


def make_graph(n_nodes, area, seed, k=3):
    rng = random.Random(seed)
    g = Graph(n_nodes)
    for i in range(n_nodes):
        g.names[i] = LOCATIONS[i] if i < len(LOCATIONS) else f"Stop-{i}"
        g.coords[i] = (round(rng.uniform(0, area), 1), round(rng.uniform(0, area), 1))
    g.coords[0] = (round(area / 2, 1), round(area / 2, 1))  # depot near the centre

    def road(a, b):
        d = math.dist(g.coords[a], g.coords[b])
        return round(max(0.5, d * rng.uniform(1.0, 1.35)), 1)

    have = set()
    for i in range(n_nodes):
        near = sorted((j for j in range(n_nodes) if j != i),
                      key=lambda j: math.dist(g.coords[i], g.coords[j]))[:k]
        for j in near:
            key = (min(i, j), max(i, j))
            if key not in have:
                have.add(key)
                g.add_edge(i, j, road(i, j))
    comp, c = _components(g)          # guarantee a connected road network
    while c > 1:
        best = None
        for a in range(n_nodes):
            for b in range(a + 1, n_nodes):
                if comp[a] != comp[b]:
                    d = math.dist(g.coords[a], g.coords[b])
                    if best is None or d < best[0]:
                        best = (d, a, b)
        _, a, b = best
        g.add_edge(a, b, road(a, b))
        comp, c = _components(g)
    return g


def make_parcels(n_parcels, n_nodes, seed):
    rng = random.Random(seed + 1)
    return [Parcel(id=pid, dest=rng.randint(1, n_nodes - 1), weight=rng.randint(1, 10),
                   priority=rng.randint(1, 5), deadline=round(rng.uniform(2, 24) * 2) / 2)
            for pid in range(1, n_parcels + 1)]


def make_dataset(name, n_nodes, n_parcels, capacity, seed=42, area=None, k=3):
    area = area or max(20, int(math.sqrt(n_nodes) * 7))
    g = make_graph(n_nodes, area, seed, k)
    return Dataset(name=name, graph=g, parcels=make_parcels(n_parcels, n_nodes, seed),
                   capacity=capacity)
