"""Tests for node layout metrics and label non-overlap."""

from __future__ import annotations

from PyQt5.QtGui import QFont, QFontMetrics

from comfy_graph_bind.layout import (
    HEADER_HEIGHT,
    NODE_MIN_WIDTH,
    PADDING,
    PORT_INDENT,
    ROW_HEIGHT,
    node_metrics,
)
from comfy_graph_bind.node_item import format_label


class _FakeNode:
    def __init__(self, title: str = "Test") -> None:
        self.type = title
        self.title = title
        self.inputs = []
        self.outputs = []


def test_width_grows_with_long_input_label():
    short = node_metrics(
        _FakeNode("X"),
        input_count=1,
        output_count=0,
        input_labels=["a"],
    )
    long = node_metrics(
        _FakeNode("X"),
        input_count=1,
        output_count=0,
        input_labels=["very_long_input_property_name"],
    )
    assert long.width > short.width


def test_width_grows_with_long_output_label():
    short = node_metrics(
        _FakeNode("X"),
        input_count=0,
        output_count=1,
        output_labels=["a"],
    )
    long = node_metrics(
        _FakeNode("X"),
        input_count=0,
        output_count=1,
        output_labels=["very_long_output_property_name"],
    )
    assert long.width > short.width


def test_width_grows_with_long_title():
    short = node_metrics(_FakeNode("X"), input_count=0, output_count=0)
    long = node_metrics(_FakeNode("A very long title indeed"), input_count=0, output_count=0)
    assert long.width > short.width


def test_width_at_least_min():
    m = node_metrics(_FakeNode("X"), input_count=0, output_count=0)
    assert m.width >= NODE_MIN_WIDTH


def test_height_grows_with_input_count():
    low = node_metrics(_FakeNode("X"), input_count=1, output_count=0, input_labels=["x"])
    high = node_metrics(
        _FakeNode("X"),
        input_count=5,
        output_count=0,
        input_labels=["x"] * 5,
    )
    assert high.height > low.height


def test_height_formula():
    m = node_metrics(_FakeNode("X"), input_count=3, output_count=1, input_labels=["a", "b", "c"])
    expected_h = HEADER_HEIGHT + 3 * ROW_HEIGHT + 2 * PADDING
    assert m.height == expected_h


def _fm() -> QFontMetrics:
    font = QFont()
    font.setPointSize(8)
    return QFontMetrics(font)


def test_label_rects_do_not_overlap(qtbot, sample_graph):
    """For every node in the sample graph, ensure the input and output
    paint rectangles do not overlap horizontally and that both labels
    fit inside their respective rect."""
    from PyQt5.QtWidgets import QApplication

    _ = QApplication.instance() or QApplication([])

    fm = _fm()
    from comfy_graph_bind import EditorConfig, GraphEditor

    editor = GraphEditor(
        sample_graph,
        EditorConfig(workflow_name="x", start_outputs=[]),
    )
    for node in editor.scene().node_items():
        half = node.metrics.width / 2.0
        max_row = max(len(node._inputs), len(node._outputs))
        for row in range(max_row):
            input_rect = None
            output_rect = None
            if row < len(node._inputs):
                _idx, name, _type, iw = node._inputs[row]
                label = format_label(name, iw)
                text_w = fm.horizontalAdvance(label)
                rect_w = half - 1.5 * PADDING - PORT_INDENT
                input_rect = {
                    "left": PADDING + PORT_INDENT,
                    "right": PADDING + PORT_INDENT + rect_w,
                    "text_w": text_w,
                }
            if row < len(node._outputs):
                _idx, name, _type, ow = node._outputs[row]
                label = format_label(name, ow)
                text_w = fm.horizontalAdvance(label)
                rect_w = half - 1.5 * PADDING - PORT_INDENT
                output_rect = {
                    "left": half + PADDING / 2,
                    "right": half + PADDING / 2 + rect_w,
                    "text_w": text_w,
                }
            if input_rect and output_rect:
                assert input_rect["right"] <= output_rect["left"], (
                    f"Node {node.node_id} row {row}: "
                    f"input rect right ({input_rect['right']}) > "
                    f"output rect left ({output_rect['left']})"
                )
            if input_rect:
                assert input_rect["text_w"] <= (input_rect["right"] - input_rect["left"]), (
                    f"Node {node.node_id} row {row}: input label width "
                    f"({input_rect['text_w']}) exceeds rect width"
                )
            if output_rect:
                assert output_rect["text_w"] <= (output_rect["right"] - output_rect["left"]), (
                    f"Node {node.node_id} row {row}: output label width "
                    f"({output_rect['text_w']}) exceeds rect width"
                )
