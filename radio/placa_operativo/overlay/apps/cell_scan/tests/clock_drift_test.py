FRAME = 2_400_000

def fit(anchors):
    slopes = []
    for i, a in enumerate(anchors):
        for b in anchors[i + 1:]:
            periods = round((b - a) / FRAME)
            if periods >= 2:
                slopes.append(((b - a - periods * FRAME) / (periods * FRAME)) * 1e6)
    if len(slopes) < 3:
        return None
    slopes.sort()
    med = slopes[len(slopes) // 2]
    return med if max(abs(v - med) for v in slopes) < 1000 else None

for ppm in (64, -64, 0):
    anchors = [round(i * FRAME * (1 + ppm / 1e6)) for i in (0, 2, 5, 9, 12)]
    value = fit(anchors)
    assert value is not None and abs(value - ppm) < 1.0
assert fit([0, FRAME, FRAME * 2]) is None
assert fit([0, FRAME * 2, FRAME * 4, FRAME * 7 + 80_000]) is None
stale = [0, 2 * FRAME * (1 + 500 / 1e6), 4 * FRAME * (1 + 500 / 1e6)]
retained = [0, 2 * FRAME, 4 * FRAME, 7 * FRAME, 9 * FRAME]
assert abs(fit(stale) - 500) < 1
assert fit(retained) == 0
print('PASS synthetic clock drift')
