"""Phase 2a - Parcel prioritisation: sorting algorithms.

Sort key = (deadline ascending, priority descending, id): the most urgent / most important
parcel comes first.  The pipeline uses MERGE SORT: O(n log n) worst case, stable, and well
suited to sorting records.  The other sorts are kept for the runtime comparison in Phase 4.
"""
import random


def parcel_key(p):
    return (p.deadline, -p.priority, p.id)


def insertion_sort(a, key=parcel_key):
    a = list(a)
    for i in range(1, len(a)):
        cur, kc = a[i], key(a[i])
        j = i - 1
        while j >= 0 and key(a[j]) > kc:
            a[j + 1] = a[j]
            j -= 1
        a[j + 1] = cur
    return a


def merge_sort(a, key=parcel_key):
    a = list(a)
    if len(a) <= 1:
        return a
    mid = len(a) // 2
    left, right = merge_sort(a[:mid], key), merge_sort(a[mid:], key)
    out, i, j = [], 0, 0
    while i < len(left) and j < len(right):
        if key(left[i]) <= key(right[j]):
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    out.extend(left[i:]); out.extend(right[j:])
    return out


def quick_sort(a, key=parcel_key):
    a = list(a)
    rng = random.Random(7)

    def qs(lo, hi):
        while lo < hi:
            p = key(a[rng.randint(lo, hi)])
            i, j = lo, hi
            while i <= j:
                while key(a[i]) < p: i += 1
                while key(a[j]) > p: j -= 1
                if i <= j:
                    a[i], a[j] = a[j], a[i]
                    i += 1; j -= 1
            if j - lo < hi - i:     # recurse into the smaller part -> O(log n) stack
                qs(lo, j); lo = i
            else:
                qs(i, hi); hi = j
    qs(0, len(a) - 1)
    return a


def heap_sort(a, key=parcel_key):
    a = list(a)
    n = len(a)

    def sift(root, end):
        while True:
            child = 2 * root + 1
            if child >= end:
                return
            if child + 1 < end and key(a[child]) < key(a[child + 1]):
                child += 1
            if key(a[root]) < key(a[child]):
                a[root], a[child] = a[child], a[root]
                root = child
            else:
                return
    for s in range(n // 2 - 1, -1, -1):
        sift(s, n)
    for end in range(n - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        sift(0, end)
    return a


def python_sort(a, key=parcel_key):
    return sorted(a, key=key)


SORTERS = {"merge": merge_sort, "quick": quick_sort, "heap": heap_sort,
           "insertion": insertion_sort, "timsort": python_sort}
