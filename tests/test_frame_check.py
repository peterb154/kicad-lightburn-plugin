import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "plugins"))

from frame_check import NO_NET, is_short, nets_at_frame_edge  # noqa: E402

M = -0.10


def test_single_pour_reaching_every_edge_is_fine():
    items = [("GND", 0, 0, 40, 30), ("SIG", 5, 5, 10, 10)]
    nets = nets_at_frame_edge(items, M)
    assert nets == ["GND"]
    assert not is_short(nets)


def test_two_nets_on_one_edge_short():
    # The gauge-ring case: pour and a track both reach the bottom edge.
    items = [("GND", 0, 0, 40, 25), ("/ROLL_SP", 30, 20, 32, 30)]
    nets = nets_at_frame_edge(items, M)
    assert nets == ["/ROLL_SP", "GND"]
    assert is_short(nets)


def test_two_nets_on_different_edges_short():
    # The strip outside a rectangular frame is one ring, so a left-edge net
    # and a top-edge net are connected through the corner.
    items = [("GND", 0, 5, 20, 30), ("SIG", 25, 0, 40, 30)]
    assert is_short(nets_at_frame_edge(items, M))


def test_item_just_inside_margin_does_not_reach():
    items = [("GND", 0, 0, 40, 30), ("SIG", 0.2, 0.2, 39.8, 29.8)]
    assert nets_at_frame_edge(items, M) == ["GND"]


def test_netless_copper_counts_as_its_own_net():
    items = [("GND", 0, 0, 40, 25), ("", 10, 20, 12, 30)]
    nets = nets_at_frame_edge(items, M)
    assert NO_NET in nets
    assert is_short(nets)


def test_non_negative_margin_skips_check():
    items = [("GND", 0, 0, 40, 25), ("SIG", 30, 20, 32, 30)]
    assert nets_at_frame_edge(items, 0.0) == []
    assert nets_at_frame_edge(items, 0.5) == []


def test_empty_board():
    assert nets_at_frame_edge([], M) == []
