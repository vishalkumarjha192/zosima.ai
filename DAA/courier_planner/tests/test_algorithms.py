"""Correctness evidence (Phase 4).  Run:  python -m unittest discover -s tests -v"""
import os
import random
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.generator import make_dataset, make_parcels
from src.sorting import SORTERS, parcel_key
from src.knapsack import knapsack_dp, knapsack_bruteforce, knapsack_greedy
from src.graph import dijkstra, dijkstra_array, bellman_ford, path_to
from src.tsp import distance_matrix, nearest_neighbour, tour_length, brute_force_tsp, two_opt
from src.planner import plan_trip, plan_trips


class TestSorting(unittest.TestCase):
    def test_all_sorters_match_builtin(self):
        for n in (0, 1, 2, 17, 200):
            ps = make_parcels(n, 10, seed=n)
            expect = sorted(ps, key=parcel_key)
            for name, fn in SORTERS.items():
                self.assertEqual([p.id for p in fn(ps)], [p.id for p in expect], f"{name} n={n}")

    def test_order_is_deadline_then_priority(self):
        ps = SORTERS["merge"](make_parcels(100, 10, seed=3))
        for a, b in zip(ps, ps[1:]):
            self.assertTrue(a.deadline < b.deadline or (a.deadline == b.deadline and a.priority >= b.priority))


class TestKnapsack(unittest.TestCase):
    def test_dp_equals_bruteforce(self):
        for seed in range(25):
            ps = make_parcels(12, 6, seed)
            cap = random.Random(seed).randint(5, 40)
            best, idx, _ = knapsack_dp(ps, cap)
            ref, _ = knapsack_bruteforce(ps, cap)
            self.assertEqual(best, ref)
            self.assertLessEqual(sum(ps[i].weight for i in idx), cap)
            self.assertEqual(sum(ps[i].value for i in idx), best)

    def test_dp_never_worse_than_greedy(self):
        for seed in range(25):
            ps = make_parcels(40, 8, seed)
            self.assertGreaterEqual(knapsack_dp(ps, 60)[0], knapsack_greedy(ps, 60)[0])


class TestGraph(unittest.TestCase):
    def test_dijkstra_matches_bellman_ford_and_array(self):
        ds = make_dataset("t", 60, 5, 50, seed=5)
        for src in (0, 7, 33):
            d1, _ = dijkstra(ds.graph, src)
            d2, _ = dijkstra_array(ds.graph, src)
            d3 = bellman_ford(ds.graph, src)
            for a, b, c in zip(d1, d2, d3):
                self.assertAlmostEqual(a, b, places=6)
                self.assertAlmostEqual(a, c, places=6)

    def test_path_length_equals_distance(self):
        ds = make_dataset("t", 40, 5, 50, seed=9)
        dist, prev = dijkstra(ds.graph, 0)
        w = {(u, v): x for u, v, x in ds.graph.edges()}
        w.update({(v, u): x for (u, v), x in list(w.items())})
        for t in range(1, 40):
            p = path_to(prev, 0, t)
            self.assertAlmostEqual(sum(w[(a, b)] for a, b in zip(p, p[1:])), dist[t], places=6)


class TestTSP(unittest.TestCase):
    def test_nn_valid_tour_and_ratio(self):
        ratios = []
        for seed in range(12):
            ds = make_dataset("t", 30, 5, 50, seed=seed)
            stops = [0, 3, 8, 12, 15, 21, 25, 28]
            mat, _ = distance_matrix(ds.graph, stops)
            t = nearest_neighbour(mat)
            self.assertEqual(sorted(t), list(range(len(stops))))
            opt, _ = brute_force_tsp(mat)
            self.assertGreaterEqual(tour_length(mat, t) + 1e-9, opt)
            ratios.append(tour_length(mat, t) / opt)
        self.assertLess(max(ratios), 2.0)

    def test_two_opt_never_worse(self):
        ds = make_dataset("t", 50, 5, 50, seed=2)
        stops = list(range(0, 50, 2))
        mat, _ = distance_matrix(ds.graph, stops)
        t = nearest_neighbour(mat)
        self.assertLessEqual(tour_length(mat, two_opt(mat, t)), tour_length(mat, t) + 1e-9)


class TestPipeline(unittest.TestCase):
    def test_plan_respects_capacity_and_visits_all_selected(self):
        ds = make_dataset("t", 30, 60, 50, seed=11)
        r = plan_trip(ds, ds.parcels)
        self.assertLessEqual(r["weight_used"], 50)
        dests = {p["dest"] for p in r["selected"]}
        self.assertEqual(dests, set(r["route_nodes"]) - {0})
        self.assertEqual(r["route_nodes"][0], 0)
        self.assertEqual(r["route_nodes"][-1], 0)

    def test_all_trips_deliver_each_parcel_once(self):
        ds = make_dataset("t", 20, 40, 40, seed=4)
        trips, left = plan_trips(ds, max_trips=100)
        ids = [p["id"] for t in trips for p in t["selected"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len(ids) + len(left), 40)


if __name__ == "__main__":
    unittest.main()
