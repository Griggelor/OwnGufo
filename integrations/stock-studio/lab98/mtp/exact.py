"""Finite exact references. No dependency on production sampler or GPU code."""
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from struct import pack, unpack
import unittest

EOS = 2


def lattice(n):
    return [tuple(F(i, n) for i in row) for row in product(range(n+1), repeat=3) if sum(row) == n]


def weights(*row):
    return tuple(F(x, sum(row)) for x in row)


def verify(p, drawn, declared):
    """Enumerate all possible accepted and corrected output masses."""
    if len(p) != len(drawn) or len(p) != len(declared) or sum(p) != 1 or sum(drawn) != 1:
        raise ValueError("bad proposal")
    if min(*p, *drawn, *declared) < 0 or any(a and not b for a, b in zip(drawn, declared)):
        raise ValueError("unsupported candidate")
    # Keep drawn and declared independent to expose ordering and rounding faults.
    keep = tuple(a * min(1, b / c) if a else F() for a, b, c in zip(drawn, p, declared))
    residual = tuple(max(F(), x-y) for x, y in zip(p, declared))
    mass = sum(residual)
    correction = tuple((1-sum(keep))*x for x in
                       (tuple(w/mass for w in residual) if mass else p))
    return keep, correction


def output(p, q, exposed):
    return tuple(map(sum, zip(*verify(p, q, exposed))))


def target(prefix):
    # First token, last token and order all affect the next target.
    idx = (len(prefix)+sum((i+1)*x for i, x in enumerate(prefix))) % 4
    return (weights(1, 2, 1), weights(2, 1, 0), weights(0, 1, 3), weights(2, 2, 1))[idx]


def draft(prefix):
    return (weights(2, 1, 1), weights(3, 0, 1), weights(1, 1, 1))[len(prefix) % 3]


def sequences(prefix, count, model):
    # Independent serial oracle that explicitly terminates on EOS.
    if count == 0 or prefix[-1:] == (EOS,):
        return {prefix: F(1)}
    result = {}
    for i, prob in enumerate(model(prefix)):
        if prob:
            for path, tail in sequences(prefix+(i,), count-1, model).items():
                result[path] = prob * tail
    return result


def linear(cap, width, alternative=False, adaptive=False, wrong_history=False):
    """Enumerate complete paths over arbitrarily many rounds and bonus draws."""
    result = defaultdict(F)
    counts = defaultdict(F)

    def visit(path, mass, remaining, branch=False):
        if not mass:
            return
        if len(path) == cap or path[-1:] == (EOS,):
            result[path] += mass
            return
        p = target(path + ((1,) if wrong_history and branch else ()))
        if not remaining or len(path)+1 == cap:
            counts["bonus_or_final"] += mass
            for i, prob in enumerate(p):
                visit(path+(i,), mass * prob, width)
            return
        q = draft(path)
        # Bind the backup to the hypothesis BEFORE seeing the correction.
        backup = sorted(range(3), key=lambda x: (-q[x], x))[1]
        accepted, corrected = verify(p, q, q)
        for i in range(3):
            # A causal choice affects only the next unmade draft, never this one.
            keep = remaining-1 if not adaptive or i == 0 else 0
            visit(path+(i,), mass * accepted[i], keep)
            branch_ok = alternative and backup == i and remaining > 1 and i != EOS
            if branch_ok:
                counts["backup"] += mass * corrected[i]
            visit(path+(i,), mass * corrected[i], remaining-1 if branch_ok else width, branch_ok)
    visit((), F(1), width)
    return dict(result), counts


def joint_block(cap, width):
    """Full path-space maximal coupling, requiring every target branch as an oracle."""
    result = defaultdict(F)

    def visit(prefix, mass):
        if len(prefix) >= cap or prefix[-1:] == (EOS,):
            result[prefix] += mass
            return
        n = min(width, cap-len(prefix))
        p = sequences(prefix, n, target)
        q = sequences(prefix, n, draft)
        keys = sorted(set(p) | set(q))
        p_row, q_row = (tuple(d.get(k, F()) for k in keys) for d in (p, q))
        kept, corrected = verify(p_row, q_row, q_row)
        for k, a, b in zip(keys, kept, corrected):
            if a:
                for path, bonus in sequences(k, int(len(k)<cap), target).items():
                    visit(path, mass*a*bonus)
            if b:
                visit(k, mass*b)
    visit((), F(1))
    return dict(result)


class TestLaws(unittest.TestCase):
    def test_s06_lattice(self):
        rows = lattice(4)
        self.assertEqual(len(rows), 15)
        for p, q in product(rows, repeat=2):
            # Presence adjustment with a factor 1/2 for each generated ID.
            for seen in product((False, True), repeat=3):
                adjusted = weights(*(v/(2 if flag else 1) for v, flag in zip(q, seen)))
                kept, corrected = verify(p, adjusted, adjusted)
                self.assertEqual(sum(kept), sum(map(min, p, adjusted)))
                self.assertEqual(tuple(map(sum, zip(kept, corrected))), p)

    def test_s06_incorrect_coupling(self):
        p, q, alt = weights(1, 1, 2), weights(2, 1, 1), weights(3, 2, 3)
        self.assertEqual(sum(verify(p, q, q)[0]), F(3, 4))
        self.assertEqual(sum(verify(p, alt, alt)[0]), F(7, 8))
        self.assertEqual(output(p, alt, q), weights(3, 4, 9))
        # Equal totals cannot detect a permutation of only the IDs.
        self.assertNotEqual(output(p, q, q[::-1]), p)
        self.assertEqual(output(p[::-1], q[::-1], q[::-1]), p[::-1])
        with self.assertRaises(ValueError):
            verify(p, alt, weights(1, 0, 1))

    def test_s06_rounding(self):
        # Continuous-uniform law. Only the float exposure is rounded here.
        def single(x):
            return F(unpack("<f", pack("<f", float(x)))[0])
        p = weights(1, 1, 2)
        q = weights(1, 1, 1)
        rounded = tuple(map(single, q))
        self.assertLess(abs(sum(rounded)-1), F(1, 100000))
        delta = max(abs(a-b) for a, b in zip(p, output(p, q, rounded)))
        self.assertGreater(delta, 0)
        self.assertLess(delta, F(1, 10000000))
        epsilon = F(1, 2**40)
        tiny = (p[0]+epsilon, p[1]-epsilon, p[2])
        self.assertEqual(sum(verify(p, tiny, tiny)[1]), epsilon)
        self.assertEqual(output(p, tiny, tiny), p)
        self.assertEqual(tuple(map(single, tiny)), p)
        self.assertEqual(output(p, tiny, p), tiny)
        self.assertEqual(single(F(1, 2**151)), 0)

    def test_s07_backup_is_not_an_extra_emission(self):
        # The correction is already one emission. Only a further child can help.
        p, q = weights(2, 6, 2), weights(6, 3, 1)
        _, correction = verify(p, q, q)
        self.assertEqual(correction[1], F(3, 10))
        self.assertLess(correction[1], sum(correction))
        self.assertEqual(output(p, q, q), p)
        # Replacing every correction by the backup skews the law.
        self.assertNotEqual(tuple(k+(sum(correction) if i == 1 else 0)
                                  for i, k in enumerate(verify(p, q, q)[0])), p)

    def test_s08_masks_and_commit(self):
        # Two sibling chains, six candidate nodes, isolated ancestor visibility.
        tree = [(0,), (1,), (0, 1), (1, 0), (0, 1, 0), (1, 0, 1)]
        masks = [sum(1 << i for i, a in enumerate(tree) if path[:len(a)] == a)
                 for path in tree]
        self.assertEqual(masks, [1, 2, 5, 10, 21, 42])
        for path, mask in zip(tree, masks):
            state = tuple(a[-1] for i, a in enumerate(tree) if mask & (1 << i))
            self.assertEqual(state, path)
            self.assertEqual(target(state), target(path))
            for n in range(len(path)+1):
                self.assertEqual(target(state[:n]), target(path[:n]))
        # A stray sibling can stay invisible for one row, then alter the next.
        clean, leaked = (0, 1, 0), (0, 1, 1, 0)
        self.assertEqual(target(clean), target(leaked))
        self.assertNotEqual(target(clean+(1,)), target(leaked+(1,)))

    def test_s08_s09_linear(self):
        for cap in range(1, 7):
            expected = sequences((), cap, target)
            self.assertEqual(sum(expected.values()), 1)
            for width in range(1, 4):
                for backup, adaptive in product((False, True), repeat=2):
                    paths, counts = linear(cap, width, backup, adaptive)
                    self.assertEqual(paths, expected)
                    if cap == 6 and width == 3 and backup:
                        self.assertGreater(counts["backup"], 0)
        self.assertNotEqual(linear(6, 3, True, False, True)[0], sequences((), 6, target))

    def test_s09_block(self):
        for cap in range(1, 7):
            for width in range(1, 4):
                self.assertEqual(joint_block(cap, width), sequences((), cap, target))

    def test_a09_selection_after_draw(self):
        p = weights(1, 1, 0)
        # Keep A, redraw from p when B was seen.
        self.assertEqual(p[0] + p[1]*p[0], F(3, 4))
        self.assertNotEqual(p[0] + p[1]*p[0], p[0])
        self.assertEqual(output(p, p, p), p)


if __name__ == "__main__":
    unittest.main()
