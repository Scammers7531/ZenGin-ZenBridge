"""Tor kamery fabularnej (zCCSCamera) między klatkami kluczowymi. Czyste funkcje, bez backendów.

Silnik prowadzi kamerę i jej cel osobnymi splajnami w zegarze klatek. Styczne to schemat Kochanka-Bartelsa (tension, bias, continuity)
z poprawką na nierówne odstępy czasu; dla zer daje zwykły splajn przez punkty. Zgodność z silnikiem: scripts/app/scenario_editing_tools.py.
"""
import bisect

SPLINE, LINEAR, STEP = "spline", "linear", "step"
# zTCamTrj_KFType: 0 undefined, 1 smooth, 2 linear, 3 step, 4 slow, 5 fast, 6 custom. slow i fast to spline z innym rozkładem prędkości.
MOTION = {0: SPLINE, 1: SPLINE, 2: LINEAR, 3: STEP, 4: SPLINE, 5: SPLINE, 6: SPLINE}
APPROXIMATE = {4, 5}


def _tangents(frames, i, get):
    """Styczne segmentu i -> i+1 w jego własnym parametrze 0..1."""
    a, b = frames[i], frames[i + 1]
    pa, pb = get(a), get(b)
    here = [y - x for x, y in zip(pa, pb)]
    dt = b["time"] - a["time"]

    def side(frame, before, after, dt_before, dt_after, outgoing):
        t, bias, c = (float(frame.get(k, 0.0)) for k in ("tension", "bias", "continuity"))
        k1 = (1 - t) * (1 + bias) * ((1 + c) if outgoing else (1 - c)) / 2
        k2 = (1 - t) * (1 - bias) * ((1 - c) if outgoing else (1 + c)) / 2
        total = dt_before + dt_after
        scale = 2 * (dt_after if outgoing else dt_before) / total if total > 0 else 1.0
        return [(k1 * x + k2 * y) * scale for x, y in zip(before, after)]

    if i > 0:
        prev = frames[i - 1]
        out = side(a, [y - x for x, y in zip(get(prev), pa)], here, a["time"] - prev["time"], dt, True)
    else:
        out = [(1 - float(a.get("tension", 0.0))) * d for d in here]
    if i + 2 < len(frames):
        nxt = frames[i + 2]
        into = side(b, here, [y - x for x, y in zip(pb, get(nxt))], dt, nxt["time"] - b["time"], False)
    else:
        into = [(1 - float(b.get("tension", 0.0))) * d for d in here]
    return out, into


def sample(frames, time, field="position", motion="motion_type"):
    """Wartość pola klatki (liczba albo wektor) w chwili `time`; przed pierwszą i po ostatniej klatce wartość skrajna."""
    def get(frame):
        value = frame[field]
        return list(value) if isinstance(value, (list, tuple)) else [value]

    def result(values):
        return values if isinstance(frames[0][field], (list, tuple)) else values[0]

    if not frames:
        return None
    if len(frames) == 1 or time <= frames[0]["time"]:
        return result(get(frames[0]))
    if time >= frames[-1]["time"]:
        return result(get(frames[-1]))
    i = max(0, bisect.bisect_right([f["time"] for f in frames], time) - 1)
    a, b = frames[i], frames[i + 1]
    dt = b["time"] - a["time"]
    if dt <= 0:
        return result(get(b))
    u = (time - a["time"]) / dt
    kind = MOTION.get(int(a.get(motion, 0)), SPLINE)
    pa, pb = get(a), get(b)
    if kind == STEP:
        return result(pa)
    if kind == LINEAR:
        return result([x + (y - x) * u for x, y in zip(pa, pb)])
    out, into = _tangents(frames, i, get)
    h1, h2 = 2 * u ** 3 - 3 * u ** 2 + 1, -2 * u ** 3 + 3 * u ** 2
    h3, h4 = u ** 3 - 2 * u ** 2 + u, u ** 3 - u ** 2
    return result([h1 * x + h2 * y + h3 * m + h4 * n for x, y, m, n in zip(pa, pb, out, into)])


def times_are_ordered(frames):
    return all(a["time"] < b["time"] for a, b in zip(frames, frames[1:]))


def length_until(frames, steps=40):
    """Długość toru od początku do każdej klatki (całkowanie próbkami)."""
    out, total = [0.0], 0.0
    for a, b in zip(frames, frames[1:]):
        last = sample(frames, a["time"])
        for k in range(1, steps + 1):
            point = sample(frames, a["time"] + (b["time"] - a["time"]) * k / steps)
            total += sum((p - q) ** 2 for p, q in zip(point, last)) ** 0.5
            last = point
        out.append(total)
    return out


def retimed(frames, total_time, mode):
    """Nowe czasy klatek: scale (te same proporcje), even (równe odstępy), distance (stała prędkość wzdłuż toru)."""
    if len(frames) < 2:
        return [0.0] * len(frames)
    if mode == "even":
        return [total_time * i / (len(frames) - 1) for i in range(len(frames))]
    if mode == "scale":
        first, span = frames[0]["time"], frames[-1]["time"] - frames[0]["time"]
        if span <= 0:
            raise ValueError("klatki mają ten sam czas; użyj mode=even albo distance")
        return [(f["time"] - first) / span * total_time for f in frames]
    if mode == "distance":
        ordered = frames if times_are_ordered(frames) else [{**f, "time": float(i)} for i, f in enumerate(frames)]
        lengths = length_until(ordered)
        if lengths[-1] <= 0:
            raise ValueError("wszystkie klatki stoją w jednym miejscu; użyj mode=even")
        least = total_time * 1e-3  # dwie klatki w tym samym miejscu nadal potrzebują rosnącego czasu
        out = [0.0]
        for d in lengths[1:]:
            out.append(max(out[-1] + least, d / lengths[-1] * total_time))
        return [t / out[-1] * total_time for t in out]
    raise ValueError("mode: scale, even albo distance")
