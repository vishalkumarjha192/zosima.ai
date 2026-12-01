#!/usr/bin/env python3
"""Smart Courier Planner - web dashboard (standard library only).

  python dashboard.py                 -> http://127.0.0.1:8000   (live: change dataset/capacity/sorter, re-run)
  python dashboard.py --port 9000
  python dashboard.py --export        -> dashboard/dashboard_static.html (offline snapshot, just double-click)
"""
import argparse
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from src.models import Dataset                    # noqa: E402
from src.generator import make_dataset, make_parcels  # noqa: E402
from src.planner import plan_trips                # noqa: E402
from src.sorting import SORTERS                   # noqa: E402
from src import benchmark                         # noqa: E402

DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "outputs")
INDEX = os.path.join(ROOT, "dashboard", "index.html")
NAMES = ["small", "medium", "large", "xlarge"]


def run_plan(body):
    name = body.get("dataset", "small")
    if name == "random":
        g = body.get("generate", {})
        nodes = max(5, min(400, int(g.get("nodes", 40))))
        parcels = max(1, min(2000, int(g.get("parcels", 80))))
        ds = make_dataset("random", nodes, parcels, int(g.get("capacity", 60)), int(g.get("seed", 1)))
    else:
        if name not in NAMES:
            raise ValueError("unknown dataset")
        ds = Dataset.load(os.path.join(DATA, f"{name}.json"))
    if body.get("capacity"):
        ds.capacity = max(10, min(2000, int(body["capacity"])))
    sorter = body.get("sorter", "merge")
    if sorter not in SORTERS:
        raise ValueError("unknown sorter")
    all_trips = bool(body.get("all_trips"))
    trips, pending = plan_trips(ds, max_trips=60 if all_trips else 1, sorter=sorter,
                                use_2opt=bool(body.get("two_opt")))
    d = ds.to_dict()
    return {"dataset": d, "trips": trips, "pending": len(pending)}


def run_sort_compare(n):
    n = max(10, min(20000, n))
    ps = make_parcels(n, 50, seed=n)
    out = {}
    for name, fn in SORTERS.items():
        if name == "insertion" and n > 3000:
            out[name] = None
            continue
        t = time.perf_counter()
        fn(ps)
        out[name] = round((time.perf_counter() - t) * 1000, 3)
    return {"n": n, "ms": out}


def load_benchmark():
    p = os.path.join(OUT, "benchmark_results.json")
    if os.path.exists(p):
        with open(p) as f:
            return json.load(f)
    res = benchmark.run_all(DATA, quick=True)
    benchmark.save(res, OUT)
    return res


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload, ctype="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = urlparse(self.path).path
        if path in ("/", "/index.html"):
            with open(INDEX, "rb") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if path == "/api/datasets":
            return self._send(200, NAMES + ["random"])
        if path == "/api/benchmark":
            return self._send(200, load_benchmark())
        self._send(404, {"error": "not found"})

    def do_POST(self):
        path = urlparse(self.path).path
        try:
            n = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(n) or b"{}")
            if path == "/api/plan":
                return self._send(200, run_plan(body))
            if path == "/api/benchmark_run":
                res = benchmark.run_all(DATA, quick=True)
                return self._send(200, res)
            if path == "/api/sort_compare":
                return self._send(200, run_sort_compare(int(body.get("n", 1000))))
            self._send(404, {"error": "not found"})
        except Exception as e:  # report problems to the UI instead of crashing
            self._send(400, {"error": str(e)})

    def log_message(self, fmt, *args):
        pass


def export_static(path):
    plans = {n: run_plan({"dataset": n, "sorter": "merge", "two_opt": True}) for n in NAMES}
    html = open(INDEX, encoding="utf-8").read()
    blob = json.dumps({"plans": plans, "benchmark": load_benchmark()})
    html = html.replace("/*__STATIC__*/null", blob.replace("</", "<\\/"))
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    print("Wrote", os.path.relpath(path, ROOT))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--export", action="store_true")
    a = ap.parse_args()
    if a.export:
        export_static(os.path.join(ROOT, "dashboard", "dashboard_static.html"))
    else:
        srv = ThreadingHTTPServer((a.host, a.port), Handler)
        print(f"Dashboard running at http://{a.host}:{a.port}  (Ctrl+C to stop)")
        try:
            srv.serve_forever()
        except KeyboardInterrupt:
            print("\nbye")
