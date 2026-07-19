"""Visual representation of a link between two ports.

A :class:`LinkItem` is a bezier path drawn between two anchor points in
scene coordinates. The scene updates the anchors whenever the source
or destination port moves, which lets links follow the nodes as the
user drags them.
"""

from __future__ import annotations

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QColor, QPainterPath, QPen
from PyQt5.QtWidgets import QGraphicsItem, QGraphicsPathItem

from .layout import LINK_CONTROL_OFFSET
from .port_item import PortRef


class LinkItem(QGraphicsPathItem):
    """A rope-like link between two ports."""

    def __init__(self, link_id: int, source: PortRef, target: PortRef) -> None:
        super().__init__()
        self._link_id = link_id
        self._source = source
        self._target = target
        self._source_pos = QPointF()
        self._target_pos = QPointF()
        self._color = QColor("#3fb950" if source.is_start else "#666666")
        self.setPen(QPen(self._color, 2.0, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        self.setZValue(1.0)
        self.setFlag(QGraphicsItem.ItemIsSelectable, False)
        self._rebuild_path()

    @property
    def link_id(self) -> int:
        return self._link_id

    @property
    def source(self) -> PortRef:
        return self._source

    @property
    def target(self) -> PortRef:
        return self._target

    def set_endpoints(self, source_pos: QPointF, target_pos: QPointF) -> None:
        """Move the link to the given absolute scene positions."""
        self._source_pos = QPointF(source_pos)
        self._target_pos = QPointF(target_pos)
        self._rebuild_path()

    def _rebuild_path(self) -> None:
        path = QPainterPath()
        sx, sy = self._source_pos.x(), self._source_pos.y()
        tx, ty = self._target_pos.x(), self._target_pos.y()
        path.moveTo(sx, sy)
        dx = max(abs(tx - sx) * 0.5, LINK_CONTROL_OFFSET)
        c1 = QPointF(sx + dx, sy)
        c2 = QPointF(tx - dx, ty)
        path.cubicTo(c1, c2, QPointF(tx, ty))
        self.setPath(path)
