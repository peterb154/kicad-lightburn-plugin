"""Tie plotting, the isolation transform and layer colouring together.

Every intermediate is built in a temp directory; only the combined
LB_<side>.svg files land in the output folder, because those are the only
ones meant to be imported. Importing the per-layer parts separately loses the
shared origin (LightBurn centres each import), so leaving them lying next to
the real output is a trap. "Keep intermediate files" puts them back for
debugging.
"""
import os
import shutil
import tempfile

import pcbnew

try:
    from . import plot, transform, drills, layers, inkscape, frame_check
    from . import geometry, raster
except ImportError:
    import plot
    import transform
    import drills
    import layers
    import inkscape
    import frame_check
    import geometry
    import raster

# Output lands in this subfolder of the board's own directory, so it follows
# whichever board is open rather than pointing at one fixed path.
DEFAULT_SUBDIR = "Production"

SIDES = {"F.Cu": pcbnew.F_Cu, "B.Cu": pcbnew.B_Cu}
MASKS = {"F.Cu": pcbnew.F_Mask, "B.Cu": pcbnew.B_Mask}
SILKS = {"F.Cu": pcbnew.F_SilkS, "B.Cu": pcbnew.B_SilkS}


class Options(object):
    def __init__(self, outdir, offset_mm=0.0, margin_mm=0.0,
                 frame_to_copper=False, do_front=True,
                 do_back=True, invert=True, do_drills=False, do_cuts=False,
                 do_registration=False, do_mask_f=False, do_mask_b=False,
                 do_silk_f=False, do_silk_b=False, keep_intermediates=False,
                 output="svg", line_interval_mm=0.025,
                 studio_scale=1.075, pocket_clearance_mm=0.10):
        self.outdir = outdir
        self.offset_mm = offset_mm
        self.margin_mm = margin_mm
        self.frame_to_copper = frame_to_copper
        self.do_front = do_front
        self.do_back = do_back
        self.invert = invert
        self.do_drills = do_drills
        self.do_cuts = do_cuts
        self.do_registration = do_registration
        self.do_mask_f = do_mask_f
        self.do_mask_b = do_mask_b
        self.do_silk_f = do_silk_f
        self.do_silk_b = do_silk_b
        self.keep_intermediates = keep_intermediates
        self.output = output
        self.line_interval_mm = line_interval_mm
        self.studio_scale = studio_scale
        self.pocket_clearance_mm = pocket_clearance_mm


def _positive_layer(board, layer_id, work, tag, purpose, mirror, produced,
                    log, label):
    """Plot a layer as positive artwork with no moat offset.

    Returns the SVG path, or None when the side has nothing on that layer.
    """
    raw = plot.plot_layer(board, layer_id, work, "%s_%s" % (tag, purpose))
    produced.append(raw)
    art = os.path.join(work, "%s_%s.svg" % (tag, purpose))
    try:
        st = transform.isolate(raw, art, 0.0, invert=False, mirror=mirror)
    except transform.TransformError:
        # With invert=False, isolate only raises when the union finds no
        # geometry -- i.e. the layer is empty on this side. Revisit this if
        # isolate grows other checks on the positive path.
        log("  %s: nothing on this side, layer skipped" % label)
        return None
    log("  %s: %d subpaths" % (label, st["subpaths"]))
    return art


def _warn_frame_short(board, layer, name, margin_mm, log):
    """Copper-sized frame: name the nets the unburned rim would short."""
    nets = frame_check.nets_at_frame_edge(frame_check.collect(board, layer),
                                          margin_mm)
    if not frame_check.is_short(nets):
        return
    log("  WARNING: %s copper from %d nets reaches the frame edge: %s. The "
        "unburned strip outside the frame SHORTS them. Untick 'Frame follows "
        "the copper' to frame from the board outline."
        % (name, len(nets), ", ".join(nets)))


def _board_name(board):
    name = os.path.basename(board.GetFileName() or "")
    return os.path.splitext(name)[0] or "board"


class _Studio(object):
    """The ComMarker Studio PNG settings shared by both sides."""

    def __init__(self, board, opt, outline, frame, log):
        self.opt = opt
        self.name = _board_name(board)
        self.pocket = plot.board_outline_mm(board, opt.pocket_clearance_mm)
        # Same canvas for both sides: it is symmetric about X=0, so the
        # mirrored pocket gives the same box. A board-outline frame with a
        # positive margin puts copper outside the pocket, so it counts too.
        self.box = raster.canvas(self.pocket + (frame or []),
                                 opt.line_interval_mm)
        log("Studio PNGs: canvas %.2f x %.2f mm, type %.2f x %.2f mm at "
            "X=0 Y=0 (scale %.3f), %.0f DPI"
            % (self.box[2], self.box[3], self.box[2] * opt.studio_scale,
               self.box[3] * opt.studio_scale, opt.studio_scale,
               raster.dpi(opt.line_interval_mm)))
        if raster.off_centre(outline) > 0.10:
            log("  NOTE: the drill/place origin is far from the board's "
                "centre. The canvas is centred on the origin, so it is "
                "larger than the board, and X=0 Y=0 in Studio is the origin, "
                "not the board centre.")

    def write(self, tag, art, mirror, work, log):
        """The copper and pocket PNGs for one side.

        Their SVGs stay in `work` even with "Keep intermediate files": the
        shared LightBurn page would be put on them and they would no longer
        match the PNG canvas.
        """
        side = tag.split("_")[0]
        pocket = geometry.mirror_x0(self.pocket) if mirror else self.pocket
        svgs = (
            ("Cu", raster.filled_svg(
                art, os.path.join(work, tag + "_studio_cu.svg"), self.box)),
            ("Pocket", raster.line_svg(
                pocket, os.path.join(work, tag + "_studio_pocket.svg"),
                self.box, raster.POCKET_LINE_MM)),
        )
        pngs = []
        for kind, svg in svgs:
            png = os.path.join(work, raster.file_name(
                self.name, side, kind, self.box, self.opt.studio_scale))
            raster.to_png(svg, png, self.box, self.opt.line_interval_mm)
            log("  -> %s" % os.path.basename(png))
            pngs.append(png)
        return pngs


def _build(board, opt, work, log):
    """Produce every output inside `work`. Returns (finals, pngs, all_files).

    finals are the combined SVGs, pngs the Studio PNGs.
    """
    # The board outline with no margin applied. This is what decides which
    # holes lie outside the board, so it must not move when the frame
    # options do.
    outline = plot.board_outline_mm(board)
    board_bbox = geometry.bbox(outline)
    frame = None if opt.frame_to_copper \
        else plot.board_outline_mm(board, opt.margin_mm)
    ax, ay = plot.aux_origin_mm(board)
    if frame is None:
        log("Board %.2f x %.2f mm; frame follows the copper (margin %.2f mm); "
            "aux origin %.3f, %.3f mm"
            % (board_bbox[2], board_bbox[3], opt.margin_mm, ax, ay))
        if opt.margin_mm >= 0:
            # The frame is a rectangle; the dilated copper has rounded
            # corners. At margin 0 they coincide along the straight edges and
            # the leftover is a zero-width ring that still burns.
            log("  NOTE: a copper-sized frame needs a negative margin to "
                "clear the rim; at %.2f mm a hairline ring survives."
                % opt.margin_mm)
        else:
            log("  NOTE: assumes a pour reaching the rim. On bare laminate "
                "a negative margin can leave copper at the copper extent.")
    else:
        fb = geometry.bbox(frame)
        log("Board-outline frame %.2f x %.2f mm (margin %.2f mm, %d ring(s)); "
            "aux origin %.3f, %.3f mm"
            % (fb[2], fb[3], opt.margin_mm, len(frame), ax, ay))

    png = opt.output == "png"
    cuts_svg = plot.plot_layer(board, pcbnew.Edge_Cuts, work, "Edge_Cuts") \
        if opt.do_cuts and not png else None
    finals, produced = [], ([cuts_svg] if cuts_svg else [])
    pngs = []
    studio = _Studio(board, opt, outline, frame, log) if png else None

    for name, do_it, mirror in (("F.Cu", opt.do_front, False),
                                ("B.Cu", opt.do_back, True)):
        if not do_it:
            continue
        tag = name.replace(".", "_")
        # Always plot UNMIRRORED. KiCad's SetMirror flips about the page
        # centre, not X=0; the X=0 flip is applied inside transform.isolate.
        # Doing both would double-mirror the copper off the frame entirely.
        raw = plot.plot_layer(board, SIDES[name], work, tag, mirror=False)
        produced.append(raw)
        art = os.path.join(work, "%s_%s.svg"
                           % (tag, "iso" if opt.invert else "positive"))
        fr = frame
        if fr is not None and mirror:
            fr = geometry.mirror_x0(fr)
        st = transform.isolate(raw, art, opt.offset_mm,
                               frame=fr if opt.invert else None,
                               margin_mm=opt.margin_mm,
                               invert=opt.invert, mirror=mirror)
        log("%s: %s, %d subpaths (copper had %d)"
            % (name, "isolation" if opt.invert else "positive copper",
               st["subpaths"], st["copper_subpaths"]))
        if opt.invert and frame is None:
            _warn_frame_short(board, SIDES[name], name, opt.margin_mm, log)
        if studio:
            pngs.extend(studio.write(tag, art, mirror, work, log))
            produced.append(art)
            continue    # the LightBurn layers and combined SVG are not used

        srcs = [("copper", art)]
        # F.Mask/B.Mask are the mask OPENINGS -- the regions to ablate off a
        # coated board. Silkscreen is marked as drawn. Both are positive.
        extras = (("mask", MASKS, opt.do_mask_f, opt.do_mask_b, "solder mask"),
                  ("silk", SILKS, opt.do_silk_f, opt.do_silk_b, "silkscreen"))
        for purpose, layer_ids, do_f, do_b, label in extras:
            if not (do_f if name == "F.Cu" else do_b):
                continue
            extra = _positive_layer(board, layer_ids[name], work, tag, purpose,
                                    mirror, produced, log, label)
            if extra:
                srcs.append((purpose, extra))
        if opt.do_drills or opt.do_registration:
            inside, reg = drills.partition(board, outline)
            if opt.do_drills and inside:
                d, n = drills.write_svg(board, raw,
                                        os.path.join(work, tag + "_drills.svg"),
                                        mirror_about_x0=mirror, holes=inside)
                srcs.append(("drills", d))
                log("  drills: %d holes" % n)
            if opt.do_registration and reg:
                d, n = drills.write_svg(board, raw,
                                        os.path.join(work, tag + "_reg.svg"),
                                        mirror_about_x0=mirror, holes=reg)
                srcs.append(("fiducials", d))
                log("  registration: %d holes outside the board outline" % n)
        if cuts_svg:
            # Cutting the outline from the back means the cut path must be
            # mirrored about X=0 too, or it will not register with the flip.
            if mirror:
                side_cuts = os.path.join(work, tag + "_cuts.svg")
                transform.mirror_file(cuts_svg, side_cuts)
            else:
                side_cuts = cuts_svg
            srcs.append(("cuts", side_cuts))

        combined = os.path.join(work, "LB_%s.svg" % tag)
        _, counts = layers.combine(srcs, combined)
        log("  -> %s" % os.path.basename(combined))
        for purpose, lb_layer, label in layers.layer_map([p for p, _ in srcs]):
            log("       %-4s %-22s %d object(s)"
                % (lb_layer, label, counts.get(purpose, 0)))
        finals.append(combined)
        produced.extend([p for _, p in srcs] + [combined])

    return finals, pngs, produced + pngs


def _share_page(finals, produced, log):
    """Give every file one page, symmetric about X=0 so both sides coincide."""
    boxes = [b for b in (inkscape.drawing_bbox_mm(os.path.dirname(f),
                                                  os.path.basename(f))
                         for f in finals) if b]
    if not boxes:
        return
    xs = max(max(abs(b[0]), abs(b[0] + b[2])) for b in boxes)
    y0 = min(b[1] for b in boxes)
    y1 = max(b[1] + b[3] for b in boxes)
    pad = 1.0
    box = (-xs - pad, y0 - pad, 2 * (xs + pad), (y1 - y0) + 2 * pad)
    for f in produced:
        if os.path.isfile(f):
            layers.set_canvas(f, box)
    log("Shared page: %.2f x %.2f mm, origin at page centre X"
        % (box[2], box[3]))


def _warn_stale_pngs(board, opt, pngs, log):
    """Name older Studio PNGs left beside the new ones. Never deletes."""
    if not pngs:
        return
    name = _board_name(board)
    for side in ("F", "B"):
        old = raster.stale(opt.outdir, name, side, pngs)
        if old:
            log("  WARNING: older %s-side Studio PNGs with other sizes are in "
                "the output folder and must not be imported: %s"
                % (side, ", ".join(old)))


def default_outdir(board):
    """<board dir>/Production, or ~ if the board has never been saved."""
    base = os.path.dirname(board.GetFileName() or "") if board else ""
    return os.path.join(base or os.path.expanduser("~"), DEFAULT_SUBDIR)


def resolve_outdir(board, raw):
    """Normalise a typed output path and create it.

    A typed path may carry surrounding whitespace, a ~, an env var, or be
    relative. os.makedirs expands none of those: "~/out" creates a directory
    literally named "~" in the process cwd, and a relative path lands wherever
    KiCad happens to be running from -- both look to the user like the folder
    was never created.
    """
    path = (raw or "").strip()
    if not path:
        raise transform.TransformError("No output folder given.")
    path = os.path.expanduser(os.path.expandvars(path))
    if not os.path.isabs(path):
        base = os.path.dirname(board.GetFileName() or "") or os.getcwd()
        path = os.path.join(base, path)
    path = os.path.normpath(path)
    if os.path.exists(path) and not os.path.isdir(path):
        raise transform.TransformError(
            "Output path is a file, not a folder:\n" + path)
    try:
        if not os.path.isdir(path):
            os.makedirs(path)
    except OSError as e:
        raise transform.TransformError(
            "Could not create the output folder:\n%s\n\n%s" % (path, e))
    if not os.access(path, os.W_OK):
        raise transform.TransformError("Output folder is not writable:\n" + path)
    return path


def run(board, opt, log=None):
    log = log or (lambda m: None)
    if not (opt.do_front or opt.do_back):
        raise transform.TransformError("No copper layer selected.")
    if opt.output not in ("svg", "png"):
        raise ValueError("output must be 'svg' or 'png', not %r" % opt.output)
    opt.outdir = resolve_outdir(board, opt.outdir)
    log("Output folder: " + opt.outdir)

    work = tempfile.mkdtemp(prefix="klb_out_")
    try:
        finals, pngs, produced = _build(board, opt, work, log)
        _share_page(finals, [f for f in produced if f.endswith(".svg")], log)
        keep = produced if opt.keep_intermediates else finals + pngs
        written = []
        for src in sorted(set(keep)):
            dst = os.path.join(opt.outdir, os.path.basename(src))
            shutil.copyfile(src, dst)
            written.append(dst)
        if not opt.keep_intermediates and finals:
            log("Wrote only the combined file(s); import these.")
        if pngs:
            log("Import each PNG into Studio at the size in its name, at "
                "X=0 Y=0. Cut the pocket and test-fit before burning copper.")
        _warn_stale_pngs(board, opt, pngs, log)
        return sorted(written)
    finally:
        shutil.rmtree(work, ignore_errors=True)
