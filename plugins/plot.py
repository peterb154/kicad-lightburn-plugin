"""Plot board layers to SVG via pcbnew's PLOT_CONTROLLER.

Everything is plotted with SetUseAuxOrigin(True) so the copper artwork, the
drill artwork and KiCad's Excellon output all share the drill/place origin.
That origin is the datum the whole fixture flow is built on.
"""
import os

import pcbnew


class PlotError(RuntimeError):
    pass


def aux_origin_mm(board):
    ds = board.GetDesignSettings()
    for attr in ("GetAuxOrigin", "m_AuxOrigin"):
        o = getattr(ds, attr, None)
        if o is None:
            continue
        o = o() if callable(o) else o
        return pcbnew.ToMM(o.x), pcbnew.ToMM(o.y)
    return 0.0, 0.0


# Arc-to-segment tolerance for growing the outline by the margin. 5um is far
# below anything the laser resolves.
OUTLINE_MAX_ERROR_MM = 0.005


def board_outline_mm(board, margin_mm=0.0):
    """Board outline as closed rings in mm, relative to the aux origin.

    Holes (cutouts) come back as rings too; fill the result even-odd. A
    non-zero margin grows the outline outward, and shrinks the holes, by
    that much.
    """
    poly = pcbnew.SHAPE_POLY_SET()
    # Do not let KiCad infer an outline: with no Edge.Cuts it falls back to
    # the bbox of everything, which would size the frame from nothing real.
    if not board.GetBoardPolygonOutlines(poly, False) or \
            poly.OutlineCount() == 0:
        raise PlotError(
            "Board outline is empty or not closed -- Edge.Cuts has no closed "
            "shape, so the isolation frame cannot be sized. Fix the board "
            "outline first (DRC reports where it is open).")
    if margin_mm:
        n = poly.OutlineCount()
        poly.Inflate(pcbnew.FromMM(margin_mm),
                     pcbnew.CORNER_STRATEGY_ROUND_ALL_CORNERS,
                     pcbnew.FromMM(OUTLINE_MAX_ERROR_MM))
        # A big enough negative margin shrinks an outline to nothing. Its
        # copper would then never be burned, so refuse rather than drop it.
        if poly.OutlineCount() < n:
            raise PlotError(
                "Frame margin %.2f mm shrinks the board outline away (%d of "
                "%d outline(s) left). Use a smaller negative margin."
                % (margin_mm, poly.OutlineCount(), n))
    ax, ay = aux_origin_mm(board)
    rings = []
    for i in range(poly.OutlineCount()):
        chains = [poly.Outline(i)] + [poly.Hole(i, j)
                                      for j in range(poly.HoleCount(i))]
        for c in chains:
            pts = [c.CPoint(k) for k in range(c.PointCount())]
            rings.append([(pcbnew.ToMM(p.x) - ax, pcbnew.ToMM(p.y) - ay)
                          for p in pts])
    return rings


def plot_layer(board, layer_id, outdir, suffix, mirror=False):
    """Plot one layer to SVG. Returns the file path.

    Silkscreen plots keep the text fields placed on them (refs, values) and
    are clipped out of mask openings, so marking never lands on a bare pad.
    """
    silk = layer_id in (pcbnew.F_SilkS, pcbnew.B_SilkS)
    ctl = pcbnew.PLOT_CONTROLLER(board)
    opt = ctl.GetPlotOptions()
    opt.SetOutputDirectory(outdir)
    opt.SetUseAuxOrigin(True)      # share the drill/place datum
    opt.SetPlotFrameRef(False)     # no page border
    opt.SetPlotValue(silk)
    opt.SetPlotReference(silk)
    opt.SetSubtractMaskFromSilk(silk)
    opt.SetMirror(mirror)
    opt.SetNegative(False)
    opt.SetScale(1.0)
    opt.SetDrillMarksType(pcbnew.DRILL_MARKS_NO_DRILL_SHAPE)  # solid copper
    if hasattr(opt, "SetSvgPrecision"):
        try:
            opt.SetSvgPrecision(6)
        except TypeError:
            opt.SetSvgPrecision(6, False)
    ctl.SetColorMode(False)
    if not ctl.OpenPlotfile(suffix, pcbnew.PLOT_FORMAT_SVG, suffix):
        raise PlotError("Could not open plot file for " + suffix)
    ctl.SetLayer(layer_id)
    ok = ctl.PlotLayer()
    path = ctl.GetPlotFileName()
    ctl.ClosePlot()
    if not ok:
        raise PlotError("PlotLayer failed for " + suffix)
    if not os.path.isfile(path):
        raise PlotError("Plot reported success but produced no file: " + path)
    return path
