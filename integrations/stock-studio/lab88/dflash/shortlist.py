"""G88: exakte Gegenprobe in rotierten Koordinaten, ohne Gewichte oder HIP."""
from fractions import Fraction as F
import unittest


def scores(row):
    # x = (1,...,1), keine gemeinsame Richtung (paarweise +/- Zeilen).
    # k=14 und step=1/14. RMS-Vergleich quadriert, kein Wurzelfehler.
    square = sum(v*v for v in row)
    far2 = F(996, 1000)**2 * F(square, len(row))
    sign = [1 if v >= 0 else -1 for v in row]
    code = [s * (3 if v*v >= far2 else 1) for v, s in zip(row, sign)]
    def dot(bits):
        scale = F(square, sum(v*s for v, s in zip(row, bits)))
        return scale * sum(bits)
    return dot(sign), dot(code), sum(row)


def threshold(peaks):
    top = max(peaks)
    width = (top - min(peaks)) / 256
    if not width:
        return top
    bins = [0] * 256
    for v in peaks:
        bins[min(255, (top-v)//width)] += 1
    seen = 0
    for i, count in enumerate(bins):
        seen += count
        if seen * 3 >= len(peaks):
            return top - (i+1)*width
    raise AssertionError("fehlende Gruppen")


def screen(rows):
    peaks = [max(a for a, _, _ in rows[i:i+32]) for i in range(0, len(rows), 32)]
    limit = threshold(peaks)
    kept = [i for i, (a, _, _) in enumerate(rows) if a >= limit]
    if len(kept) < 64:
        raise ValueError("Gegenprobe setzt mindestens 64 Kandidaten voraus")
    short = sorted(kept, key=lambda i: rows[i][1], reverse=True)[:64]
    return limit, max(rows[i][2] for i in short)


def heap(n):
    unit = 2**21
    return ((n + unit - 1) // unit) * unit


class Probe(unittest.TestCase):
    def test_histogram(self):
        for count in (1, 2, 3, 4, 8, 255, 256, 257, 7760):
            peaks = [F(i) for i in range(count)]
            limit = threshold(peaks)
            self.assertGreaterEqual(3*sum(v >= limit for v in peaks), count)
        self.assertEqual(threshold([F(-3)]*8), -3)
        self.assertEqual(threshold([F(0), F(128), F(256)]), 255)

    def test_lost_winner(self):
        for cols in (2048, 2560):
            for value, expected in ((3, 0), (1, cols)):
                # Kontrollfall mit durchweg positiven Einträgen.
                row = ((3,)*3 + (-1,)*5 if value == 3 else (1,)*8) * (cols//8)
                zero = (1, -1) * (cols//2)
                plus = scores(row)
                minus = scores(tuple(-v for v in row))
                self.assertEqual(minus, tuple(-v for v in plus))
                self.assertEqual(scores(zero), (0, 0, 0))
                self.assertEqual(scores(zero[::-1]), (0, 0, 0))
                if value == 3:
                    self.assertEqual(plus, (-F(4*cols, 7), cols//2, cols//2))
                rows = [plus, minus] + [scores(zero), scores(zero[::-1])]*127
                for shift in (0, 1, 31, 32, 127, 255):
                    permuted = rows[shift:] + rows[:shift]
                    self.assertEqual(screen(permuted), (0, expected))
                    self.assertEqual(max(v[2] for v in permuted), plus[2])

    def test_live_allocations(self):
        mib = 2**20
        self.assertEqual([heap(n) for n in (2*mib-1, 2*mib, 2*mib+1)],
                         [2*mib, 2*mib, 4*mib])
        scratch = 64 * (20 * (5*4 + 4*4) + 6 + 1) * 4
        self.assertEqual(scratch, 186112)
        for cols, retained, overlap in ((2048, 158, 162), (2560, 198, 202)):
            q2 = 248320 * (cols//256) * 84
            self.assertEqual(heap(q2) - heap(scratch), retained*mib)
            self.assertEqual(heap(q2) + heap(scratch), overlap*mib)


if __name__ == "__main__":
    unittest.main()
