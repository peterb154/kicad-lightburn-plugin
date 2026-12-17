"""Warn when a copper-sized frame would short nets together.

With "Frame follows the copper" the frame is a rectangle pulled in from the
copper extent by |margin|. Board area outside it is never burned, so it stays
raw copper. That leftover strip is one connected piece on a rectangular board
(it runs round all four sides), and anything whose copper crosses the frame
edge touches it. Two different nets crossing it are shorted.

The dilation offset cancels out: the frame edge sits at
max_edge + offset + margin, and an item's moat reaches max_edge + offset only
if its raw edge is within |margin| of max_edge. So the check works on raw
item bounding boxes.

Bounding boxes over-approximate (an L-shaped pour, a diagonal track), so this
can warn when the copper does not really reach the edge. That is the safe
side for a warning; do not turn it into an error without real geometry.
"""

NO_NET = "<no net>"


def nets_at_frame_edge(items, margin_mm):
    """Nets whose copper crosses the frame edge.

    items: [(net, x0, y0, x1, y1)] raw copper bboxes in mm, any origin.
    Returns a sorted list of net names; empty when margin_mm >= 0, since the
    frame then stands at or outside the copper extent.
    """
    if margin_mm >= 0 or not items:
        return []
    ex0 = min(i[1] for i in items)
    ey0 = min(i[2] for i in items)
    ex1 = max(i[3] for i in items)
    ey1 = max(i[4] for i in items)
    reach = -margin_mm
    hits = set()
    for net, x0, y0, x1, y1 in items:
        if (x0 < ex0 + reach or y0 < ey0 + reach or
                x1 > ex1 - reach or y1 > ey1 - reach):
            hits.add(net or NO_NET)
    return sorted(hits)


def is_short(nets):
    """More than one net on the leftover strip means they are shorted."""
    return len(nets) > 1


def _bbox_mm(bb):
    import pcbnew
    return (pcbnew.ToMM(bb.GetLeft()), pcbnew.ToMM(bb.GetTop()),
            pcbnew.ToMM(bb.GetRight()), pcbnew.ToMM(bb.GetBottom()))


def _zone_bbox(zone, layer):
    # The fill, not the outline: KiCad clips the fill back from Edge.Cuts,
    # and that clearance is exactly what the copper-sized frame is built on.
    polys = zone.GetFilledPolysList(layer)
    return polys.BBox() if polys.OutlineCount() else None


def collect(board, layer):
    """[(net, x0, y0, x1, y1)] in mm for every copper item on layer."""
    items = []

    def add(item, bb):
        if bb is not None:
            net = item.GetNetname() if hasattr(item, "GetNetname") else ""
            items.append((net,) + _bbox_mm(bb))

    for t in board.GetTracks():
        if t.IsOnLayer(layer):
            add(t, t.GetBoundingBox())
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            if pad.IsOnLayer(layer):
                add(pad, pad.GetBoundingBox())
        for g in fp.GraphicalItems():
            if g.GetLayer() == layer:
                add(g, g.GetBoundingBox())
        # GraphicalItems() leaves out the Reference/Value fields, but a
        # visible one on a copper layer is plotted, and so burned.
        for f in fp.GetFields():
            if f.GetLayer() == layer and f.IsVisible():
                add(f, f.GetBoundingBox())
    for z in board.Zones():
        if z.IsOnLayer(layer) and not z.GetIsRuleArea():
            add(z, _zone_bbox(z, layer))
    for d in board.GetDrawings():
        if d.GetLayer() == layer:
            add(d, d.GetBoundingBox())
    return items
