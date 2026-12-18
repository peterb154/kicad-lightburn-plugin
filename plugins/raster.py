"""1-bit PNGs for ComMarker Studio (#11).

Studio's vector hatch fill mangles the copper SVG, but it burns 1-bit PNGs
correctly. It ignores the PNG's DPI and burns images about 7% small, so the
size to type is put in the file name, already scaled.

Every PNG for a side shares one canvas, symmetric about the drill/place
origin, so typing the same W/H and X/Y in Studio stacks them exactly and the
mirrored back files share the front's centre.

All coordinates are mm relative to the aux origin, the same user units as
every other SVG this plugin writes.
"""
import glob
import math
import os
import struct
import xml.etree.ElementTree as ET

try:
    from . import geometry, inkscape, layers
except ImportError:
    import geometry
    import inkscape
    import layers

SVG_NS = "http://www.w3.org/2000/svg"

# The pocket is the cut line through card, and also what to run as red
# light for the line-up.
POCKET_LINE_MM = 0.15
# White border round the pocket, so its line is never clipped by the canvas
# edge and a little copper past the board edge still fits.
CANVAS_PAD_MM = 0.5
# Outline is no longer written (#13); it stays here so stale() still names
# the old files.
KINDS = ("Cu", "Pocket", "Outline")


def dpi(interval_mm):
    """Studio's line interval as DPI: one pixel per line."""
    return 25.4 / interval_mm


def canvas(rings, interval_mm, pad_mm=CANVAS_PAD_MM):
    """(x, y, w, h) in mm, centred on (0, 0) and a whole number of pixels.

    rings bound everything drawn on any of the side's PNGs.
    """
    hx = max(abs(x) for r in rings for x, _ in r) + pad_mm
    hy = max(abs(y) for r in rings for _, y in r) + pad_mm
    # Snap each HALF to whole pixels, so the centre stays on a pixel edge.
    hx = math.ceil(hx / interval_mm - 1e-9) * interval_mm
    hy = math.ceil(hy / interval_mm - 1e-9) * interval_mm
    return (-hx, -hy, 2 * hx, 2 * hy)


def off_centre(rings):
    """How far the board's bbox centre is from the origin, as a fraction.

    The canvas is centred on the origin, so a board whose origin is at a
    corner gets a canvas twice its size, and "centre of the field" means
    the corner.
    """
    x, y, w, h = geometry.bbox(rings)
    return max(abs(x + w / 2) / w if w else 0.0,
               abs(y + h / 2) / h if h else 0.0)


def file_name(board, side, kind, box, scale):
    """<board>_<side>_<kind>_<W>x<H>mm.png, W/H already scaled for Studio."""
    return "%s_%s_%s_%.2fx%.2fmm.png" % (board, side, kind,
                                        box[2] * scale, box[3] * scale)


def _root(box):
    x, y, w, h = box
    return ET.Element("{%s}svg" % SVG_NS, {
        "version": "1.1",
        "width": "%.6fmm" % w, "height": "%.6fmm" % h,
        "viewBox": "%.6f %.6f %.6f %.6f" % (x, y, w, h),
    })


def filled_svg(src, dst, box):
    """Copy a filled artwork SVG's geometry, black even-odd, onto box.

    The paint is replaced, transforms kept: the back side's X=0 mirror can
    live on a group.
    """
    root = _root(box)
    grp = ET.SubElement(root, "{%s}g" % SVG_NS, {
        "style": "fill:#000000;fill-opacity:1;fill-rule:evenodd;stroke:none"})
    for el in list(ET.parse(src).getroot()):
        if not el.tag.startswith("{%s}" % SVG_NS):
            continue
        if el.tag.split("}")[-1] in layers.SKIP:
            continue
        layers.strip_paint(el)
        grp.append(el)
    ET.ElementTree(root).write(dst, xml_declaration=True, encoding="utf-8")
    return dst


def line_svg(rings, dst, box, width_mm):
    """Closed rings as black lines of width_mm, centred on the ring."""
    root = _root(box)
    ET.SubElement(root, "{%s}path" % SVG_NS, {
        "d": geometry.path_d(rings),
        "style": "fill:none;stroke:#000000;stroke-width:%g;"
                 "stroke-linejoin:round" % width_mm,
    })
    ET.ElementTree(root).write(dst, xml_declaration=True, encoding="utf-8")
    return dst


def stale(outdir, board, side, keep):
    """This side's Studio PNGs in outdir other than the ones in keep.

    The size is in the name, so a run with a new scale, clearance or board
    shape leaves the old files beside the new ones, where they are easy to
    import by mistake.
    """
    found = []
    for kind in KINDS:
        pat = "%s_%s_%s_*x*mm.png" % (glob.escape(board), side, kind)
        found += glob.glob(os.path.join(glob.escape(outdir), pat))
    keep = set(os.path.basename(k) for k in keep)
    return sorted(os.path.basename(f) for f in found
                  if os.path.basename(f) not in keep)


def png_size(path):
    """(width, height) in pixels, from the PNG header."""
    with open(path, "rb") as f:
        head = f.read(24)
    return struct.unpack(">II", head[16:24])


def to_png(svg_path, png_path, box, interval_mm):
    """Rasterise the whole page to a 1-bit PNG, black = burn.

    Checks the pixel size: if it is off, the mm in the file name are wrong
    and the layers would not stack in Studio.
    """
    inkscape.export_png(os.path.dirname(svg_path), os.path.basename(svg_path),
                        png_path, dpi(interval_mm))
    want = (int(round(box[2] / interval_mm)), int(round(box[3] / interval_mm)))
    got = png_size(png_path)
    if got != want:
        raise inkscape.InkscapeError(
            "%s is %dx%d px, expected %dx%d"
            % (os.path.basename(png_path), got[0], got[1], want[0], want[1]))
    return png_path
