"""The :class:`GraphView` widget that hosts the :class:`GraphScene`."""

from __future__ import annotations

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtGui import QKeySequence
from PyQt5.QtWidgets import QGraphicsView, QShortcut


class GraphView(QGraphicsView):
    """A view that supports zooming, panning and resetting the camera."""

    MIN_SCALE = 0.2
    MAX_SCALE = 4.0
    ZOOM_STEP = 1.15

    def __init__(self, scene) -> None:
        super().__init__(scene)
        self.setRenderHints(self.renderHints() | self.renderHints())
        from PyQt5.QtGui import QPainter

        self.setRenderHint(QPainter.Antialiasing, True)
        self.setRenderHint(QPainter.SmoothPixmapTransform, True)
        self.setDragMode(QGraphicsView.NoDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.AnchorViewCenter)
        self.setMouseTracking(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self._panning = False
        self._pan_anchor = QPointF()
        QShortcut(QKeySequence("R"), self).activated.connect(self.reset_view)
        QShortcut(QKeySequence("Ctrl+0"), self).activated.connect(self.reset_view)
        QShortcut(QKeySequence("Ctrl++"), self).activated.connect(self.zoom_in)
        QShortcut(QKeySequence("Ctrl+-"), self).activated.connect(self.zoom_out)

    # ------------------------------------------------------------------
    # Zoom helpers
    # ------------------------------------------------------------------
    def wheelEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.modifiers() & Qt.ControlModifier:
            factor = self.ZOOM_STEP if event.angleDelta().y() > 0 else 1 / self.ZOOM_STEP
            self._apply_zoom(factor)
            event.accept()
            return
        super().wheelEvent(event)

    def zoom_in(self) -> None:
        self._apply_zoom(self.ZOOM_STEP)

    def zoom_out(self) -> None:
        self._apply_zoom(1 / self.ZOOM_STEP)

    def _apply_zoom(self, factor: float) -> None:
        current = self.transform().m11()
        target = current * factor
        if target < self.MIN_SCALE or target > self.MAX_SCALE:
            return
        self.scale(factor, factor)

    # ------------------------------------------------------------------
    # Pan helpers
    # ------------------------------------------------------------------
    def mousePressEvent(self, event) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MiddleButton:
            self._panning = True
            self._pan_anchor = event.pos()
            self.viewport().setCursor(Qt.ClosedHandCursor)
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._panning:
            delta = event.pos() - self._pan_anchor
            self._pan_anchor = event.pos()
            hbar = self.horizontalScrollBar()
            vbar = self.verticalScrollBar()
            hbar.setValue(hbar.value() - delta.x())
            vbar.setValue(vbar.value() - delta.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 - Qt API
        if self._panning and event.button() == Qt.MiddleButton:
            self._panning = False
            self.viewport().setCursor(Qt.ArrowCursor)
            event.accept()
            return
        super().mouseReleaseEvent(event)

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------
    def reset_view(self) -> None:
        """Restore the default zoom (1.0) and recenter the scene."""
        self.resetTransform()
        from .scene import GraphScene

        scene = self.scene()
        if isinstance(scene, GraphScene) and scene.start_node() is not None:
            self.centerOn(scene.start_node())
        else:
            self.centerOn(QPointF(0, 0))
