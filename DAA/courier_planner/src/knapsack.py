"""Phase 2b - Box filling: 0/1 knapsack by Dynamic Programming.

dp[i][c] = best total value using the first i parcels with c kg of capacity.
    dp[i][c] = max( dp[i-1][c],  dp[i-1][c-w_i] + v_i )      (second option only if w_i <= c)
Time O(n * W), space O(n * W) (table kept so the chosen parcels can be traced back and the
table can be shown as evidence).
"""
from itertools import combinations


def knapsack_dp(items, capacity):
    n = len(items)
    dp = [[0] * (capacity + 1) for _ in range(n + 1)]
    for i in range(1, n + 1):
        w, v = items[i - 1].weight, items[i - 1].value
        prev, row = dp[i - 1], dp[i]
        for c in range(capacity + 1):
            best = prev[c]
            if w <= c and prev[c - w] + v > best:
                best = prev[c - w] + v
            row[c] = best
    chosen, c = [], capacity            # trace back
    for i in range(n, 0, -1):
        if dp[i][c] != dp[i - 1][c]:
            chosen.append(i - 1)
            c -= items[i - 1].weight
    chosen.reverse()
    return dp[n][capacity], chosen, dp


def knapsack_greedy(items, capacity):
    """Value/weight greedy heuristic (fast but not optimal) - used for comparison."""
    order = sorted(range(len(items)), key=lambda i: -items[i].value / items[i].weight)
    total, used, chosen = 0, 0, []
    for i in order:
        if used + items[i].weight <= capacity:
            used += items[i].weight
            total += items[i].value
            chosen.append(i)
    return total, sorted(chosen)


def knapsack_bruteforce(items, capacity):
    """Exponential reference solver, only for tiny inputs (used in tests)."""
    best, best_set = 0, ()
    for r in range(len(items) + 1):
        for comb in combinations(range(len(items)), r):
            if sum(items[i].weight for i in comb) <= capacity:
                v = sum(items[i].value for i in comb)
                if v > best:
                    best, best_set = v, comb
    return best, list(best_set)
