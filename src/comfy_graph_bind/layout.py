from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

from PyQt5.QtGui import QFont, QFontMetrics

HEADER_HEIGHT = 24.0
ROW_HEIGHT = 20.0
PADDING = 8.0
NODE_MIN_WIDTH = 140.0
NODE_CORNER = 6.0
PORT_RADIUS = 6.0
PORT_HOVER_RADIUS = 8.0
LINK_CONTROL_OFFSET = 60.0
PORT_INDENT = 12.0
LABEL_CHAR_PX = 6.5


@dataclass(frozen=True)
class NodeMetrics:
    width: float
    height: float
    input_rows: int
    output_rows: int

    def port_y(self, row: int) -> float:
        return HEADER_HEIGHT + PADDING + row * ROW_HEIGHT + ROW_HEIGHT / 2


def _label_font() -> QFont:
    font = QFont()
    font.setPointSize(8)
    return font


def _max_label_width(labels: Sequence[str] | None) -> float:
    if not labels:
        return 0.0
    try:
        fm = QFontMetrics(_label_font())
        return float(max(fm.horizontalAdvance(s) for s in labels))
    except (RuntimeError, ValueError):
        return max(len(s) * LABEL_CHAR_PX for s in labels)


def node_metrics(
    node: Any,
    input_count: int,
    output_count: int,
    input_labels: Sequence[str] | None = None,
    output_labels: Sequence[str] | None = None,
) -> NodeMetrics:
    rows = max(input_count, output_count)
    input_w = _max_label_width(input_labels)
    output_w = _max_label_width(output_labels)
    title_len = len(node.title or node.type)
    title_w = 12.0 + title_len * 7.0
    content_w = 2.0 * max(input_w, output_w) + 3.0 * PADDING + 2.0 * PORT_INDENT
    width = max(NODE_MIN_WIDTH, title_w, content_w)
    height = HEADER_HEIGHT + rows * ROW_HEIGHT + 2.0 * PADDING
    return NodeMetrics(width=width, height=height, input_rows=input_count, output_rows=output_count)
