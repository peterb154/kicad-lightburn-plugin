import os
import struct
import sys
import zlib

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins"))

import geometry  # noqa: E402
import inkscape  # noqa: E402
import raster  # noqa: E402

try:
    inkscape.find_inkscape()
    HAVE_INKSCAPE = True
except inkscape.InkscapeError:
    HAVE_INKSCAPE = False

needs_inkscape = pytest.mark.skipif(not HAVE_INKSCAPE,
                                    reason="Inkscape not installed")


def test_dpi_from_line_interval():
    assert raster.dpi(0.025) == pytest.approx(1016)


def test_canvas_is_centred_on_origin_even_for_an_offset_board():
    # Board from x 2..12, y -3..1: the canvas must reach |x| = 12, |y| = 3.
    box = raster.canvas([geometry.rect_ring(2, -3, 10, 4)], 0.025, pad_mm=0)
    assert box == pytest.approx((-12, -3, 24, 6))


def test_canvas_halves_snap_out_to_whole_pixels():
    box = raster.canvas([geometry.rect_ring(-1.01, -1, 2.02, 2)], 0.025,
                        pad_mm=0)
    # 1.01 mm is 40.4 px: rounds out to 41 px each side.
    assert box[2] / 0.025 == pytest.approx(82)
    assert box[0] == pytest.approx(-box[2] / 2)


def test_file_name_carries_the_scaled_size():
    name = raster.file_name("gauge-ring", "B", "Cu", (0, 0, 51.825, 47.665),
                            1.075)
    assert name == "gauge-ring_B_Cu_55.71x51.24mm.png"


def test_off_centre():
    assert raster.off_centre([geometry.rect_ring(-5, -5, 10, 10)]) == 0
    assert raster.off_centre([geometry.rect_ring(0, -5, 10, 10)]) == 0.5


def _rows(path):
    """1-bit PNG -> list of rows, each a string of '0' (black) / '1'."""
    data = open(path, "rb").read()
    w, h = struct.unpack(">II", data[16:24])
    i, raw = 8, b""
    while i < len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        if data[i + 4:i + 8] == b"IDAT":
            raw += data[i + 8:i + 8 + n]
        i += 12 + n
    raw = zlib.decompress(raw)
    stride = (w + 7) // 8 + 1
    rows = []
    for y in range(h):
        line = raw[y * stride + 1:(y + 1) * stride]  # skip the filter byte
        rows.append("".join("{:08b}".format(b) for b in line)[:w])
    return rows


@needs_inkscape
def test_filled_png_lands_on_the_right_pixels(tmp_path):
    # A 10 x 4 mm block with a 2 x 2 mm hole, centred on the origin, in an
    # artwork SVG whose own page is somewhere else entirely.
    src = tmp_path / "art.svg"
    src.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 200">'
        '<path d="{}" style="fill:#f00"/></svg>'.format(geometry.path_d(
            [geometry.rect_ring(-5, -2, 10, 4),
             geometry.rect_ring(-1, -1, 2, 2)])))
    box = (-10, -5, 20, 10)
    svg = raster.filled_svg(str(src), str(tmp_path / "cu.svg"), box)
    png = raster.to_png(svg, str(tmp_path / "cu.png"), box, 0.025)
    rows = _rows(png)
    assert (len(rows[0]), len(rows)) == (800, 400)
    mid = rows[200]                      # y = 0, through the hole
    assert mid[:200] == "1" * 200        # white left of x = -5
    assert mid[200:360] == "0" * 160     # copper from -5 to -1
    assert mid[360:440] == "1" * 80      # the hole
    assert mid[440:600] == "0" * 160
    assert rows[0] == "1" * 800


@needs_inkscape
def test_line_png_size_and_dpi(tmp_path):
    rings = [geometry.rect_ring(-5, -5, 10, 10)]
    box = raster.canvas(rings, 0.025)
    svg = raster.line_svg(rings, str(tmp_path / "o.svg"), box, 0.1)
    png = raster.to_png(svg, str(tmp_path / "o.png"), box, 0.025)
    data = open(png, "rb").read()
    at = data.index(b"pHYs")
    ppm = struct.unpack(">I", data[at + 4:at + 8])[0]
    assert ppm * 0.0254 == pytest.approx(1016, abs=0.1)
    assert data[24] == 1                 # bit depth
    rows = _rows(png)
    assert "0" in rows[len(rows) // 2]   # the left and right edges drawn


def test_stale_names_other_sizes_only(tmp_path):
    for n in ("b_F_Cu_10.00x10.00mm.png", "b_F_Cu_12.00x12.00mm.png",
              "b_F_Pocket_12.00x12.00mm.png", "b_B_Cu_12.00x12.00mm.png",
              "other_F_Cu_12.00x12.00mm.png", "b_F_Cu_notes.txt"):
        (tmp_path / n).write_text("")
    keep = [str(tmp_path / "b_F_Cu_10.00x10.00mm.png")]
    assert raster.stale(str(tmp_path), "b", "F", keep) == [
        "b_F_Cu_12.00x12.00mm.png", "b_F_Pocket_12.00x12.00mm.png"]


def test_stale_still_names_old_outline_pngs(tmp_path):
    # Outline PNGs are no longer written (#13); leftovers must still be named.
    (tmp_path / "b_F_Outline_12.00x12.00mm.png").write_text("")
    assert raster.stale(str(tmp_path), "b", "F", []) == [
        "b_F_Outline_12.00x12.00mm.png"]
