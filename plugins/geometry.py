"""Plain polygon helpers for the frame. No pcbnew, so they can be tested.

A frame is a list of closed rings [(x, y), ...] in mm. Outer outlines and
holes (board cutouts) are all just rings: the frame is filled even-odd, so
which is which never has to be tracked.
"""


def rect_ring(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h)]


def bbox(rings):
    """(x, y, w, h) of all the rings."""
    xs = [p[0] for r in rings for p in r]
    ys = [p[1] for r in rings for p in r]
    return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


def mirror_x0(rings):
    """Mirror about X=0, to match the back-side artwork."""
    return [[(-x, y) for x, y in r] for r in rings]


def path_d(rings):
    """SVG path data: one closed subpath per ring."""
    return " ".join(
        "M " + " L ".join("%.6f,%.6f" % p for p in r) + " Z" for r in rings)


def contains(rings, x, y):
    """Even-odd point-in-polygon: inside an outline and not in a hole."""
    inside = False
    for r in rings:
        n = len(r)
        for i in range(n):
            (x0, y0), (x1, y1) = r[i], r[(i + 1) % n]
            if (y0 > y) != (y1 > y) and \
                    x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
                inside = not inside
    return inside
