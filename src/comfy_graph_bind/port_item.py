"""``PortItem`` represents a single input or output port on a node.

The item is a small :class:`QGraphicsEllipseItem`. It carries a
:class:`PortRef` payload in its ``Qt.UserRole`` data so the scene can
look up the source/destination of a link without having to walk the
parent chain.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QPen
from PyQt5.QtWidgets import QGraphicsEllipseItem, QStyleOptionGraphicsItem, QWidget


@dataclass(frozen=True)
class PortRef:
    """Stable reference to a port on a node."""

    node_id: int | str
    slot_index: int
    name: str
    type: Any
    is_input: bool
    is_widget: bool = False
    is_start: bool = False

    @property
    def key(self) -> tuple[int | str, int, bool]:
        return (self.node_id, self.slot_index, self.is_input)


def _port_color(is_input: bool, is_start: bool) -> QColor:
    if is_start and not is_input:
        return QColor("#3fb950")
    return QColor("#4a9eff") if not is_input else QColor("#ff9a4a")


class PortItem(QGraphicsEllipseItem):
    """A circular port on a node."""

    def __init__(
        self,
        ref: PortRef,
        radius: float = 6.0,
    ) -> None:
        super().__init__(-radius, -radius, radius * 2, radius * 2)
        self._ref = ref
        self._radius = radius
        self._hovered = False
        color = _port_color(ref.is_input, ref.is_start)
        self.setBrush(QBrush(color))
        self.setPen(QPen(color.darker(140), 1.2))
        self.setAcceptHoverEvents(True)
        self.setFlag(QGraphicsEllipseItem.ItemIsSelectable, False)
        self.setCursor(Qt.PointingHandCursor if not ref.is_input else Qt.ArrowCursor)
        self.setZValue(2.0)
        self.setData(Qt.UserRole, ref)

    @property
    def ref(self) -> PortRef:
        return self._ref

    def scene_center(self) -> QPointF:
        return self.scenePos()

    def hoverEnterEvent(self, event):  # noqa: N802 - Qt API
        self._hovered = True
        r = PORT_HOVER_RADIUS if self._hovered else self._radius
        self.setRect(QRectF(-r, -r, r * 2, r * 2))
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):  # noqa: N802 - Qt API
        self._hovered = False
        self.setRect(QRectF(-self._radius, -self._radius, self._radius * 2, self._radius * 2))
        super().hoverLeaveEvent(event)

    def paint(  # noqa: D401 - Qt API
        self,
        painter,
        option: QStyleOptionGraphicsItem,
        widget: QWidget | None = None,
    ) -> None:  # type: ignore[override]
        del option, widget
        painter.setRenderHint(painter.Antialiasing, True)
        color = _port_color(self._ref.is_input, self._ref.is_start)
        r = PORT_HOVER_RADIUS if self._hovered else self._radius
        painter.setBrush(QBrush(color))
        painter.setPen(QPen(color.darker(160), 1.4))
        painter.drawEllipse(QPointF(0, 0), r, r)


# Late import to avoid a cycle between PortItem and layout helpers.
from .layout import PORT_HOVER_RADIUS  # noqa: E402
