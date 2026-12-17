"""KiCad copper SVG -> LightBurn isolation artwork.

Stages, matching the verified manual pipeline:
  1. union      stroked traces + pads -> one fillable outline
  2. dilate     grow copper by the moat offset (optional)
  3. frame      inject a frame as the FIRST child (bottom of z-order): the
                board outline polygon, or a rect at the copper's own extent
  4. difference frame minus copper -> the isolation regions

Stage 2 replaces Inkscape's path-outset, which does not exist as an action in
Inkscape 1.2+ (it was a verb, and verbs were removed). We instead stroke the
unioned copper by 2*offset and re-run stroke-to-path + union, which dilates the
outline by exactly `offset` on every side. Measured accurate to <1um.
"""
import os
import shutil
import tempfile
import xml.etree.ElementTree as ET

try:
    from . import inkscape, geometry
except ImportError:  # standalone / test use
    import inkscape
    import geometry

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)

# selection-ungroup removes only ONE nesting level. KiCad nests its plot in
# several <g> layers, and mirroring adds another, so a single ungroup leaves
# paths at different depths and path-union silently merges less than it should
# (verified: 10 subpaths flat vs 20 with one ungroup). Repeat until flat --
# the extra passes are no-ops once everything is at the top level.
UNION_ACTIONS = ("select-all:all;object-to-path;object-stroke-to-path;" +
                 "selection-ungroup;" * 6 + "path-union")
DIFF_ACTIONS = "select-all:all;object-to-path;path-difference"


class TransformError(RuntimeError):
    pass


def _export(actions, out_name):
    return "{};export-filename:{};export-do".format(actions, out_name)


def _paths(svg_file):
    root = ET.parse(svg_file).getroot()
    return root, root.findall(".//{%s}path" % SVG_NS)


def mirror_x0(work, src, dst):
    """Mirror about X=0 by wrapping content in scale(-1,1).

    KiCad's SetMirror mirrors about the PAGE centre (verified: x -> page_w - x),
    which does not match a physical left-right flip about the drill/place
    origin. The fixture flow pins the blank and flips about X=0, so the back
    artwork must mirror about X=0 too. Inkscape's object-to-path bakes this
    transform into the geometry during the union stage.
    """
    tree = ET.parse(os.path.join(work, src))
    root = tree.getroot()
    kids = [k for k in list(root) if k.tag.startswith("{%s}" % SVG_NS)
            and not k.tag.endswith("}defs")]
    grp = ET.SubElement(root, "{%s}g" % SVG_NS, {"transform": "scale(-1,1)"})
    for k in kids:
        root.remove(k)
        grp.append(k)
    tree.write(os.path.join(work, dst))
    return dst


def mirror_file(src_path, dst_path):
    """Mirror a whole SVG about X=0 in place of a union.

    Used for line artwork (edge cuts) that must NOT be stroke-to-path'd: the
    outline is cut along its centreline, so turning it into a filled outline
    would be wrong. The transform is left on the group; LightBurn applies it
    on import.
    """
    tree = ET.parse(src_path)
    root = tree.getroot()
    kids = [k for k in list(root) if k.tag.startswith("{%s}" % SVG_NS)
            and not k.tag.endswith("}defs")]
    grp = ET.SubElement(root, "{%s}g" % SVG_NS, {"transform": "scale(-1,1)"})
    for k in kids:
        root.remove(k)
        grp.append(k)
    tree.write(dst_path)
    return dst_path


def union(work, src, dst):
    inkscape.run_actions(work, src, _export(UNION_ACTIONS, dst))
    _, paths = _paths(os.path.join(work, dst))
    if not paths:
        raise TransformError(
            "Union produced no geometry from {}. The layer is empty, or the "
            "plot contained nothing fillable.".format(src))
    return dst


def dilate(work, src, dst, offset_mm):
    """Grow copper outward by offset_mm via stroke expansion."""
    if offset_mm <= 0:
        shutil.copyfile(os.path.join(work, src), os.path.join(work, dst))
        return dst
    stroked = "_dil_in.svg"
    tree = ET.parse(os.path.join(work, src))
    grew = 0
    for el in tree.getroot().iter("{%s}path" % SVG_NS):
        style = el.get("style", "")
        el.set("style", style.rstrip("; ") +
               ";fill:#000000;stroke:#000000;stroke-width:{:g};"
               "stroke-linejoin:round;stroke-linecap:round".format(offset_mm * 2.0))
        grew += 1
    if not grew:
        raise TransformError("No paths to dilate in " + src)
    tree.write(os.path.join(work, stroked))
    inkscape.run_actions(work, stroked, _export(UNION_ACTIONS, dst))
    return dst


def add_frame(work, src, dst, rings):
    """Insert the frame as the first child so it sits at the bottom of z-order.

    rings are closed polygons in mm. Even-odd fill makes a board cutout a
    hole in the frame, so it is not burned.
    """
    _, _, w, h = geometry.bbox(rings)
    if w <= 0 or h <= 0:
        raise TransformError("Frame has non-positive size: %.3f x %.3f mm"
                             % (w, h))
    tree = ET.parse(os.path.join(work, src))
    root = tree.getroot()
    frame = ET.Element("{%s}path" % SVG_NS, {
        "id": "klb_frame",
        "d": geometry.path_d(rings),
        "style": "fill:#000000;fill-opacity:1;fill-rule:evenodd;stroke:none",
    })
    root.insert(0, frame)
    tree.write(os.path.join(work, dst))
    return dst


def difference(work, src, dst):
    inkscape.run_actions(work, src, _export(DIFF_ACTIONS, dst))
    return dst


DRAWABLE = ("path", "rect", "circle", "ellipse", "line", "polyline", "polygon")


def _counts(work, name):
    """(drawable elements, <path> elements, total subpaths)."""
    root = ET.parse(os.path.join(work, name)).getroot()
    draw = paths = subs = 0
    for tag in DRAWABLE:
        for el in root.iter("{%s}%s" % (SVG_NS, tag)):
            draw += 1
            if tag == "path":
                paths += 1
                d = el.get("d", "")
                subs += d.count("M") + d.count("m")
    return draw, paths, subs


def _encloses(frame_rect, copper_bb, slack=0.001):
    """True when the frame stands clear of the copper bbox on every side.

    Two of the checks below only mean anything then. A board-sized frame
    stands clear, because KiCad clips a pour back from Edge.Cuts. A frame
    sized from the copper itself does not: at margin 0 its edges sit exactly
    on the copper bbox, and at a negative margin inside it -- deliberately,
    to stop the bare rim at the board edge becoming burn geometry. In both of
    those cases the difference need not reach the frame edge at all, and
    subpaths that fall on it cancel instead of surviving.
    """
    if copper_bb is None:
        return True
    fx, fy, fw, fh = frame_rect
    cx, cy, cw, ch = copper_bb
    return (cx - fx > slack and cy - fy > slack and
            (fx + fw) - (cx + cw) > slack and (fy + fh) - (cy + ch) > slack)


def _validate(work, name, frame_rect, copper_subs, copper_bb=None):
    """Fail loudly if the boolean silently did nothing.

    A failed difference leaves the frame AND the copper in the file. The
    combined bbox still equals the frame, so bbox alone cannot detect it.
    The decisive signal is that a real difference collapses every drawable
    into exactly ONE <path> carrying the copper islands as subpaths.

    frame_rect is the frame's bbox, whatever its shape. copper_subs must be
    counted on the DILATED copper -- the shape actually subtracted. Dilation
    legitimately closes holes and merges islands (a thermal gap narrower than
    2 x offset vanishes), so the pre-dilation count is no lower bound (#7).
    """
    draw, paths, subs = _counts(work, name)
    if draw != 1 or paths != 1:
        raise TransformError(
            "Difference did not merge: {} drawable element(s), {} path(s); "
            "expected exactly 1 path. The boolean failed and this artwork "
            "would be WRONG POLARITY.".format(draw, paths))
    if subs < 2:
        raise TransformError(
            "Difference produced {} subpath(s); copper islands are missing. "
            "This artwork would ablate the whole board.".format(subs))
    encloses = _encloses(frame_rect, copper_bb)
    if encloses and subs < copper_subs:
        raise TransformError(
            "Output has {} subpaths but the dilated copper had {}; islands "
            "were dropped."
            .format(subs, copper_subs))
    bb = inkscape.drawing_bbox_mm(work, name)
    if bb is None:
        raise TransformError("Could not measure output bbox.")
    if encloses:
        for got, want, axis in zip(bb, frame_rect, "xywh"):
            if abs(got - want) > 0.05:
                raise TransformError(
                    "Output {} is {:.3f}mm, expected frame {:.3f}mm -- the "
                    "difference did not use the frame.".format(axis, got, want))
    else:
        fx, fy, fw, fh = frame_rect
        if (bb[0] < fx - 0.05 or bb[1] < fy - 0.05 or
                bb[0] + bb[2] > fx + fw + 0.05 or
                bb[1] + bb[3] > fy + fh + 0.05):
            raise TransformError(
                "Output extends outside the frame -- the difference did not "
                "use the frame.")
    return {"paths": paths, "subpaths": subs, "copper_subpaths": copper_subs,
            "bbox_mm": bb}


def isolate(src_path, dst_path, offset_mm=0.20, frame=None,
            margin_mm=2.0, invert=True, mirror=False):
    """Full pipeline. Returns a stats dict. Raises TransformError on trouble.

    frame is a list of closed rings in mm (see geometry.py), or None to use
    a rect at the copper extent grown by margin_mm.
    """
    work = tempfile.mkdtemp(prefix="klb_")
    try:
        shutil.copyfile(src_path, os.path.join(work, "in.svg"))
        start = mirror_x0(work, "in.svg", "m.svg") if mirror else "in.svg"
        union(work, start, "u.svg")
        _, _, copper_subs = _counts(work, "u.svg")
        dilate(work, "u.svg", "d.svg", offset_mm)
        if not invert:
            shutil.copyfile(os.path.join(work, "d.svg"), dst_path)
            d, n, s = _counts(work, "d.svg")
            return {"paths": n, "subpaths": s, "copper_subpaths": copper_subs,
                    "bbox_mm": inkscape.drawing_bbox_mm(work, "d.svg"),
                    "inverted": False}
        copper_bb = inkscape.drawing_bbox_mm(work, "d.svg")
        if frame is None:
            if copper_bb is None:
                raise TransformError("Copper layer appears empty; no frame.")
            frame = [geometry.rect_ring(
                copper_bb[0] - margin_mm, copper_bb[1] - margin_mm,
                copper_bb[2] + 2 * margin_mm, copper_bb[3] + 2 * margin_mm)]
        frame_rect = geometry.bbox(frame)
        add_frame(work, "d.svg", "f.svg", frame)
        difference(work, "f.svg", "o.svg")
        _, _, dilated_subs = _counts(work, "d.svg")
        stats = _validate(work, "o.svg", frame_rect, dilated_subs, copper_bb)
        # Report the copper as drawn, not the dilated count the check used.
        stats["copper_subpaths"] = copper_subs
        stats["inverted"] = True
        stats["frame_mm"] = frame_rect
        shutil.copyfile(os.path.join(work, "o.svg"), dst_path)
        return stats
    finally:
        shutil.rmtree(work, ignore_errors=True)
