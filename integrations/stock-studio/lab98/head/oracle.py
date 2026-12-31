"""Tiny exact selection oracle over integer unnormalized weights, independent of the runtime."""
from copy import deepcopy
from fractions import Fraction as F
from itertools import product
import unittest

import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from audit import audit


def choose(weights, k, p, floor):
    order = sorted(weights, key=lambda x: (-weights[x], x))
    kept = order[:k] if k else order
    total = sum(weights[i] for i in kept)
    selected, mass = {}, F()
    for i in kept:
        if mass >= total*p or weights[i] < weights[order[0]]*floor:
            break
        selected[i] = weights[i]
        mass += weights[i]
    return {i: F(v, mass) for i, v in selected.items()}


def prove(known, omitted_upper, k, p, floor):
    """None means evaluate the full head. Input bounds must already be conservative."""
    if not known or not 0 < p <= 1 or not 0 <= floor <= 1 or k < 0:
        raise ValueError("invalid selection")
    if min(known.values()) <= 0 or any(w < 0 for w in omitted_upper):
        raise ValueError("invalid weights")
    upper = max(omitted_upper, default=0)
    ordered = sorted(known, key=lambda i: (-known[i], i))
    if k:
        # A tie at the edge might change the chosen IDs.
        if len(ordered) < k or known[ordered[k-1]] <= upper:
            return None
    elif p == 1:
        if upper >= known[ordered[0]]*floor:
            return None
    else:
        # Every admissible omitted mass must select the very same prefix.
        lo = sum(known.values())
        hi = lo + sum(omitted_upper)
        mass = 0
        for i in ordered:
            if known[i] <= upper:
                return None
            before, mass = mass, mass+known[i]
            if mass >= p*lo:
                if not before < p*lo <= p*hi <= mass:
                    return None
                break
        else:
            return None
    return choose(known, k, p, floor)


class Oracle(unittest.TestCase):
    def test_all(self):
        proven = fallback = 0
        for raw in product((1,2,4), repeat=4):
            for generated in product((False, True), repeat=4):
                weights = {i:w * (1 if generated[i] else 2) for i, w in enumerate(raw)}
                for k, p, floor in [(1,F(1),0),(2,F(2,3),0),(0,F(1),F(1,2)),
                                    (0,F(2,3),F(1,4)),(0,F(1,2),0)]:
                    dense = choose(weights, k, p, floor)
                    compact = prove({i:weights[i] for i in (0,1,2)}, [2*raw[3]], k,p,floor)
                    if compact is None:
                        fallback += 1
                    else:
                        proven += 1
                        self.assertEqual(dense, compact)
        self.assertEqual(proven+fallback,6480)
        self.assertTrue(proven and fallback)
        print(f"bounded selections={proven}, dense fallbacks={fallback}")

    def test_missing_winner_and_boundary(self):
        known = {2:4, 3:2}
        # A false 2-bit estimate is not a bound.
        self.assertNotEqual(prove(known,[1],1,1,0), choose({**known,1:5},1,1,0))
        self.assertIsNone(prove(known,[5],1,1,0))
        self.assertIsNone(prove(known,[4],1,1,0))
        self.assertIsNone(prove(known,[2],0,1,F(1,2)))
        self.assertIsNone(prove(known,[1],0,F(2,3),0))
        self.assertIsNone(prove(known,[4],0,1,0))
        with self.assertRaises(ValueError):
            prove(known,[-1],1,1,0)

    def test_audit(self):
        row = dict(head_us=302, trunk_us=1701, picker_us=91, list_us=10, draw_us=32,
                   round_us=2064, steps=2, rows=6, timed=2, compact=0, full=0)
        v = dict(compact=2, full=1, bonus_compact=1, bonus_full=0, listed=6,
                 overflow=1, rows=6, rounds=2)
        r = dict(generation=88,native87=dict(total=dict(row), by_rows={"mtp_3":row},head_submission=3),
                 native86=dict(total=v), path="private")
        got = audit(r)
        self.assertEqual(got["by_width"]["mtp_3"]["mean_us"]["head"],151)
        self.assertEqual(got["verification"]["bonus_compact"],1)
        self.assertNotIn("private", str(got))
        for key in ("rows","timed","head_us","picker_us","draw_us"):
            corrupt = deepcopy(r)
            corrupt["native87"]["by_rows"]["mtp_3"][key] += 1
            with self.assertRaises(ValueError):
                audit(corrupt)
        for key in ("overflow","bonus_compact","bonus_full","compact"):
            corrupt = deepcopy(r)
            corrupt["native86"]["total"][key] = 7
            with self.assertRaises(ValueError):
                audit(corrupt)


if __name__ == "__main__":
    unittest.main()
