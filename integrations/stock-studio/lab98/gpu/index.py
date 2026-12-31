"""K04 oracle for causal, masked, and tied top-k selection and split bounds."""
import heapq


def shortlist(scores, visible, capacity):
    # Simulate the lower-bound filter with a deliberately skewed sample.
    candidates = [(scores[i], -i) for i in visible]
    sample = candidates[::3]
    floor = min(heapq.nlargest(2048, sample))[0] if len(sample) >= 2048 else None
    lists = [[] for _ in range(64)]
    for value, neg in candidates:
        if floor is None or value >= floor:
            bucket = lists[(-neg // 512) % 64]
            if len(bucket) == capacity:
                return None
            bucket.append((value, neg))
    merged = [item for chunk in reversed(lists) for item in reversed(chunk)]
    return sorted(-neg for _, neg in heapq.nlargest(2048, merged))


def validate():
    for n in (8193, 65536, 128000):
        for scores in ([1] * n, [(i % 104 == 0) * 2 + (i % 5 != 0) for i in range(n)]):
            for masked in (False, True):
                visible = [i for i in range(n-1) if not masked or i % 7]
                expected = sorted(sorted(visible, key=lambda i: (-scores[i], i))[:2048])
                cap = ((n + 32767)//32768) * 512
                assert shortlist(scores, visible, cap) == expected
                assert shortlist(scores, visible, 2) is None
                if scores[0] == 1:
                    assert shortlist(scores, visible, cap) == visible[:2048]
    print("K04 host oracle: 12 masked/tied selections, 12 capacity rejections")
