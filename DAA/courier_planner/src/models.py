"""Data models for the Smart Courier Planner (Phase 1 - data design).

Parcel attributes
-----------------
id        : unique parcel number
dest      : node id of the delivery point (customer location) in the road graph
weight    : integer kg (knapsack weight)
priority  : 1 (low) .. 5 (express)
deadline  : hours from the start of the shift by which the parcel must be delivered
value     : integer "delivery value" used by the knapsack (derived from priority + urgency)

Graph format
------------
Undirected weighted graph, stored as an adjacency list.  Node 0 is always the depot.
Edge weight = road distance in km.
"""
from dataclasses import dataclass, asdict
import json


def compute_value(priority: int, deadline: float) -> int:
    """Knapsack value of a parcel: express priority dominates, urgent deadlines add a bonus."""
    return int(priority * 20 + max(0.0, 48.0 - deadline))


@dataclass
class Parcel:
    id: int
    dest: int
    weight: int
    priority: int
    deadline: float
    value: int = 0

    def __post_init__(self):
        if not self.value:
            self.value = compute_value(self.priority, self.deadline)

    def to_dict(self):
        return asdict(self)


class Graph:
    """Undirected weighted graph (adjacency list)."""

    def __init__(self, n: int = 0):
        self.n = n
        self.names = [f"N{i}" for i in range(n)]
        self.coords = [(0.0, 0.0)] * n
        self.adj = [[] for _ in range(n)]

    def add_edge(self, u: int, v: int, w: float):
        self.adj[u].append((v, w))
        self.adj[v].append((u, w))

    @property
    def edge_count(self) -> int:
        return sum(len(a) for a in self.adj) // 2

    def edges(self):
        seen = set()
        for u in range(self.n):
            for v, w in self.adj[u]:
                if (v, u) not in seen:
                    seen.add((u, v))
                    yield u, v, w

    def to_dict(self):
        return {
            "nodes": [{"id": i, "name": self.names[i], "x": self.coords[i][0], "y": self.coords[i][1]}
                      for i in range(self.n)],
            "edges": [[u, v, w] for u, v, w in self.edges()],
        }

    @staticmethod
    def from_dict(d):
        g = Graph(len(d["nodes"]))
        for nd in d["nodes"]:
            g.names[nd["id"]] = nd["name"]
            g.coords[nd["id"]] = (nd["x"], nd["y"])
        for u, v, w in d["edges"]:
            g.add_edge(u, v, w)
        return g


@dataclass
class Dataset:
    name: str
    graph: Graph
    parcels: list
    capacity: int = 50          # vehicle capacity in kg
    speed_kmph: float = 25.0    # average van speed
    service_min: float = 5.0    # minutes spent at every stop
    depot: int = 0

    def to_dict(self):
        return {
            "name": self.name, "capacity": self.capacity, "speed_kmph": self.speed_kmph,
            "service_min": self.service_min, "depot": self.depot,
            "graph": self.graph.to_dict(), "parcels": [p.to_dict() for p in self.parcels],
        }

    @staticmethod
    def from_dict(d):
        return Dataset(
            name=d["name"], graph=Graph.from_dict(d["graph"]),
            parcels=[Parcel(**p) for p in d["parcels"]],
            capacity=d.get("capacity", 50), speed_kmph=d.get("speed_kmph", 25.0),
            service_min=d.get("service_min", 5.0), depot=d.get("depot", 0))

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            json.dump(self.to_dict(), f, indent=1)

    @staticmethod
    def load(path):
        with open(path, encoding="utf-8") as f:
            return Dataset.from_dict(json.load(f))
