"""A read-only node item used to display a workflow node."""

from __future__ import annotations

from collections.abc import Callable

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QFont, QPainter, QPen
from PyQt5.QtWidgets import (
    QGraphicsItem,
    QGraphicsSceneMouseEvent,
    QStyleOptionGraphicsItem,
    QWidget,
)

from .layout import HEADER_HEIGHT, NODE_CORNER, PADDING, PORT_INDENT, ROW_HEIGHT, node_metrics
from .port_filter import PortFilter, is_widget_slot, select_input_slots
from .port_item import PortItem, PortRef


def _color_for_type(type_name: str) -> QColor:
    """Deterministically derive a header color from the node type string."""
    h = 0
    for ch in type_name:
        h = (h * 31 + ord(ch)) & 0xFFFFFF
    return QColor.fromHsv(h % 360, 160, 200)


def format_label(name: str, is_widget: bool) -> str:
    label = name or ""
    if is_widget:
        label = f"{label} (widget)"
    return label


class GraphNodeItem(QGraphicsItem):
    """Visual representation of a single (read-only) workflow node."""

    def __init__(
        self,
        node_id: int | str,
        type_name: str,
        title: str,
        pos: QPointF,
        original_pos: QPointF,
        inputs: list[tuple[int, str, str, bool]],
        outputs: list[tuple[int, str, str, bool]],
        is_start: bool = False,
    ) -> None:
        super().__init__()
        self.node_id = node_id
        self.type_name = type_name
        self.title = title or type_name
        self._original_pos = QPointF(original_pos)
        self._is_start = is_start
        self._inputs = inputs
        self._outputs = outputs
        in_labels = [format_label(name, is_widget) for _, name, _, is_widget in inputs]
        out_labels = [format_label(name, is_widget) for _, name, _, is_widget in outputs]
        self._metrics = node_metrics(
            _StubNode(self.type_name, self.title),
            input_count=len(inputs),
            output_count=len(outputs),
            input_labels=in_labels,
            output_labels=out_labels,
        )
        self._port_items: list[PortItem] = []
        self.setPos(QPointF(pos))
        self.setFlag(QGraphicsItem.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.ItemSendsGeometryChanges, True)
        self.setZValue(2.0)
        self._build_ports()

    @property
    def is_start(self) -> bool:
        return self._is_start

    @property
    def metrics(self):
        return self._metrics

    @property
    def port_items(self) -> list[PortItem]:
        return list(self._port_items)

    def input_port(self, slot_index: int) -> PortItem | None:
        for p in self._port_items:
            ref = p.ref
            if ref.is_input and ref.slot_index == slot_index:
                return p
        return None

    def output_port(self, slot_index: int) -> PortItem | None:
        for p in self._port_items:
            ref = p.ref
            if not ref.is_input and ref.slot_index == slot_index:
                return p
        return None

    def output_ports(self) -> list[PortItem]:
        return [p for p in self._port_items if not p.ref.is_input]

    def input_ports(self) -> list[PortItem]:
        return [p for p in self._port_items if p.ref.is_input]

    def reset_position(self) -> None:
        self.setPos(QPointF(self._original_pos))

    def itemChange(self, change, value):  # noqa: N802 - Qt API
        if change == QGraphicsItem.ItemPositionChange:
            from .scene import GraphScene

            scene = self.scene()
            if isinstance(scene, GraphScene):
                scene.node_moved(self)
        return super().itemChange(change, value)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:  # noqa: N802 - Qt API
        # The scene intercepts presses on ports before this fires. The body
        # drag is a no-op besides the default behaviour.
        super().mousePressEvent(event)

    def boundingRect(self) -> QRectF:  # noqa: N802 - Qt API
        return QRectF(0, 0, self._metrics.width, self._metrics.height)

    def paint(  # noqa: D401 - Qt API
        self,
        painter: QPainter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:  # type: ignore[override]
        del option, widget
        painter.setRenderHint(QPainter.Antialiasing, True)
        rect = self.boundingRect()
        header = QRectF(0, 0, rect.width(), HEADER_HEIGHT)
        header_color = _color_for_type(self.type_name)
        if self._is_start:
            header_color = QColor("#3fb950")
        painter.setBrush(QBrush(header_color))
        painter.setPen(QPen(header_color.darker(150), 1.0))
        path_rect = rect.adjusted(0, 0, -0.5, -0.5)
        painter.setBrush(QBrush(QColor("#1e1e1e")))
        painter.setPen(QPen(header_color.darker(150), 1.0))
        painter.drawRoundedRect(path_rect, NODE_CORNER, NODE_CORNER)
        painter.setBrush(QBrush(header_color))
        painter.setPen(Qt.NoPen)
        painter.drawRoundedRect(header, NODE_CORNER, NODE_CORNER)
        painter.setPen(QPen(QColor("#0a0a0a")))
        font = QFont()
        font.setPointSize(9)
        font.setBold(True)
        painter.setFont(font)
        painter.drawText(
            header.adjusted(PADDING, 0, -PADDING, 0), Qt.AlignVCenter | Qt.AlignLeft, self.title
        )
        font.setBold(False)
        font.setPointSize(8)
        painter.setFont(font)
        painter.setPen(QPen(QColor("#cccccc")))
        half = rect.width() / 2.0
        for i, (_idx, name, _type, is_widget) in enumerate(self._inputs):
            y = self._metrics.port_y(i)
            text_rect = QRectF(
                PADDING + PORT_INDENT,
                y - ROW_HEIGHT / 2,
                half - 1.5 * PADDING - PORT_INDENT,
                ROW_HEIGHT,
            )
            align = Qt.AlignVCenter | Qt.AlignLeft
            painter.drawText(text_rect, align, format_label(name, is_widget))
        for i, (_idx, name, _type, is_widget) in enumerate(self._outputs):
            y = self._metrics.port_y(i)
            text_rect = QRectF(
                half + PADDING / 2,
                y - ROW_HEIGHT / 2,
                half - 1.5 * PADDING - PORT_INDENT,
                ROW_HEIGHT,
            )
            align = Qt.AlignVCenter | Qt.AlignRight
            painter.drawText(text_rect, align, format_label(name, is_widget))
        if self.isSelected():
            sel_pen = QPen(QColor("#4a9eff"), 2.0)
            painter.setBrush(Qt.NoBrush)
            painter.setPen(sel_pen)
            painter.drawRoundedRect(path_rect, NODE_CORNER, NODE_CORNER)

    def _build_ports(self) -> None:
        self._port_items.clear()
        width = self._metrics.width
        for i, (_idx, name, type_name, is_widget) in enumerate(self._inputs):
            ref = PortRef(
                node_id=self.node_id,
                slot_index=_idx,
                name=name,
                type=type_name,
                is_input=True,
                is_widget=is_widget,
                is_start=self._is_start,
            )
            port = PortItem(ref)
            port.setParentItem(self)
            port.setPos(QPointF(0, self._metrics.port_y(i)))
            self._port_items.append(port)
        for i, (_idx, name, type_name, is_widget) in enumerate(self._outputs):
            ref = PortRef(
                node_id=self.node_id,
                slot_index=_idx,
                name=name,
                type=type_name,
                is_input=False,
                is_widget=is_widget,
                is_start=self._is_start,
            )
            port = PortItem(ref)
            port.setParentItem(self)
            port.setPos(QPointF(width, self._metrics.port_y(i)))
            self._port_items.append(port)


class _StubNode:
    """Minimal stand-in for a ``Node`` used by :func:`node_metrics`."""

    def __init__(self, type_name: str, title: str) -> None:
        self.type = type_name
        self.title = title
        self.inputs: list = []
        self.outputs: list = []


def build_node_inputs(node, mode: PortFilter) -> list[tuple[int, str, str, bool]]:
    """Return ``(slot_index, name, type, is_widget)`` for inputs shown by ``mode``."""
    slots = select_input_slots(node, mode)
    return [
        (i, s.name or "", str(s.type) if s.type is not None else "*", is_widget_slot(s))
        for i, s in enumerate(slots)
    ]


def build_node_outputs(node) -> list[tuple[int, str, str, bool]]:
    """Return ``(slot_index, name, type, is_widget)`` for every output of ``node``."""
    out: list[tuple[int, str, str, bool]] = []
    for i, s in enumerate(node.outputs):
        if s is None:
            continue
        out.append((i, s.name or "", str(s.type) if s.type is not None else "*", False))
    return out


CallableType = Callable[[QPointF, QPointF], None]
