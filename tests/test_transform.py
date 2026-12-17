import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins"))

import geometry  # noqa: E402
import inkscape  # noqa: E402
import transform  # noqa: E402

try:
    inkscape.find_inkscape()
    HAVE_INKSCAPE = True
except inkscape.InkscapeError:
    HAVE_INKSCAPE = False

needs_inkscape = pytest.mark.skipif(not HAVE_INKSCAPE,
                                    reason="Inkscape not installed")


def _slotted_pad_svg(path):
    """A 10x10mm pad with three 0.2mm slots: thermal gaps a moat closes.

    Positive coords, like a KiCad plot: the bbox query measures from the
    viewBox origin.
    """
    rings = [geometry.rect_ring(5, 5, 10, 10)]
    rings += [geometry.rect_ring(7 + 2.5 * i, 7, 0.2, 6) for i in range(3)]
    with open(path, "w") as f:
        f.write(
            '<svg xmlns="http://www.w3.org/2000/svg" width="20mm" '
            'height="20mm" viewBox="0 0 20 20">'
            '<path d="{}" style="fill:#000000;fill-rule:evenodd;'
            'stroke:none"/></svg>'.format(geometry.path_d(rings)))


def test_validate_still_catches_dropped_islands(tmp_path):
    # One path, 2 subpaths, against dilated copper that had 5: the count
    # check must raise. It fires before the bbox query, so no Inkscape.
    (tmp_path / "o.svg").write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><path d="{}"/></svg>'.format(
            geometry.path_d([geometry.rect_ring(0, 0, 10, 10),
                             geometry.rect_ring(4, 4, 2, 2)])))
    with pytest.raises(transform.TransformError, match="islands were dropped"):
        transform._validate(str(tmp_path), "o.svg", (0, 0, 10, 10), 5,
                            copper_bb=(2, 2, 6, 6))


@needs_inkscape
def test_moat_closing_holes_is_not_dropped_islands(tmp_path):
    # Regression for #7: the check compared against the copper BEFORE
    # dilation (4 subpaths: pad + 3 slots). A 0.2mm moat closes the slots,
    # so a correct output has only frame + pad = 2 and was rejected.
    src, dst = str(tmp_path / "in.svg"), str(tmp_path / "out.svg")
    _slotted_pad_svg(src)
    frame = [geometry.rect_ring(3, 3, 14, 14)]
    stats = transform.isolate(src, dst, offset_mm=0.20, frame=frame)
    assert stats["copper_subpaths"] == 4
    assert stats["subpaths"] == 2
