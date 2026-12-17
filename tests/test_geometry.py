import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins"))

import geometry  # noqa: E402

SQUARE = geometry.rect_ring(0, 0, 10, 10)
HOLE = geometry.rect_ring(4, 4, 2, 2)
# A diamond inscribed in the 10x10 box: its bbox corners are off the board,
# the way a round board's are.
DIAMOND = [(5, 0), (10, 5), (5, 10), (0, 5)]


def test_rect_ring_and_bbox():
    assert geometry.bbox([SQUARE]) == (0, 0, 10, 10)
    assert geometry.bbox([geometry.rect_ring(-2, 1, 3, 4)]) == (-2, 1, 3, 4)


def test_bbox_spans_every_ring():
    assert geometry.bbox([HOLE, geometry.rect_ring(20, 20, 1, 1)]) == \
        (4, 4, 17, 17)


def test_mirror_x0_flips_x_only():
    m = geometry.mirror_x0([SQUARE])
    assert geometry.bbox(m) == (-10, 0, 10, 10)
    assert geometry.mirror_x0(m) == [SQUARE]


def test_path_d_one_closed_subpath_per_ring():
    d = geometry.path_d([SQUARE, HOLE])
    assert d.count("M") == 2 and d.count("Z") == 2
    assert d.startswith("M 0.000000,0.000000 L 10.000000,0.000000")


def test_contains_outline():
    assert geometry.contains([SQUARE], 5, 5)
    assert not geometry.contains([SQUARE], 11, 5)


def test_contains_excludes_cutout():
    rings = [SQUARE, HOLE]
    assert geometry.contains(rings, 2, 2)
    assert not geometry.contains(rings, 5, 5)


def test_contains_bbox_corner_of_non_rect_board_is_outside():
    # The registration-hole bug: a dowel hole in the bbox corner of a
    # non-rectangular board was counted as inside the board.
    assert geometry.contains([DIAMOND], 5, 5)
    assert not geometry.contains([DIAMOND], 0.5, 0.5)


def test_near_edge_on_and_off_the_outline():
    # A castellated hole centred on the edge, either side of the line.
    assert geometry.near_edge([SQUARE], 10.0, 5.0, 0.01)
    assert geometry.near_edge([SQUARE], 10.005, 5.0, 0.01)
    assert not geometry.near_edge([SQUARE], 10.5, 5.0, 0.01)
    assert not geometry.near_edge([SQUARE], 5.0, 5.0, 0.01)


def test_near_edge_finds_hole_rings_and_diagonals():
    assert geometry.near_edge([SQUARE, HOLE], 4.0, 5.0, 0.01)
    assert geometry.near_edge([DIAMOND], 7.5, 2.5, 0.01)
