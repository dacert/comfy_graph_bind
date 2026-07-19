"""The special Start node.

The Start node is the only source of new links in the editor. It has no
inputs and an arbitrary number of user-defined outputs.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PyQt5.QtCore import QPointF
from PyQt5.QtWidgets import QGraphicsScene

from .node_item import GraphNodeItem


@dataclass(frozen=True)
class StartOutputConfig:
    """Description of a single output on the Start node."""

    name: str
    type: str = "*"

    def label(self) -> str:
        return f"{self.name} : {self.type}"


class StartNodeItem(GraphNodeItem):
    """A :class:`GraphNodeItem` with no inputs and configurable outputs."""

    START_NODE_ID = "__start_node__"
    START_POS = QPointF(-260, 0)

    def __init__(self, outputs: Sequence[StartOutputConfig], title: str = "Start") -> None:
        inputs: list[tuple[int, str, str, bool]] = []
        output_specs: list[tuple[int, str, str, bool]] = [
            (i, o.name, o.type, False) for i, o in enumerate(outputs)
        ]
        super().__init__(
            node_id=self.START_NODE_ID,
            type_name="Start",
            title=title,
            pos=self.START_POS,
            original_pos=self.START_POS,
            inputs=inputs,
            outputs=output_specs,
            is_start=True,
        )
        self._output_names: list[str] = [o.name for o in outputs]

    @property
    def output_names(self) -> list[str]:
        return list(self._output_names)

    def rebuild_outputs(self, outputs: Sequence[StartOutputConfig]) -> None:
        """Replace the current outputs and reposition the ports."""
        from .scene import GraphScene

        scene = self.scene()
        if isinstance(scene, GraphScene):
            scene.detach_links_for_node(self)
        old_ports = list(self.output_ports())
        for p in old_ports:
            if p.parentItem() is self:
                scene.removeItem(p) if scene is not None else None
        self._output_names = [o.name for o in outputs]
        self._inputs = []
        from .layout import node_metrics
        from .node_item import build_node_outputs  # local import to avoid cycle
        from .port_item import PortItem, PortRef

        stub = _StubNode("Start", self.title, outputs)
        self._outputs = build_node_outputs(stub)
        output_labels = [o.name for o in outputs]
        self._metrics = node_metrics(
            stub,
            input_count=0,
            output_count=len(outputs),
            output_labels=output_labels,
        )
        for i, o in enumerate(outputs):
            ref = PortRef(
                node_id=self.node_id,
                slot_index=i,
                name=o.name,
                type=o.type,
                is_input=False,
                is_widget=False,
                is_start=True,
            )
            port = PortItem(ref)
            port.setParentItem(self)
            port.setPos(QPointF(self._metrics.width, self._metrics.port_y(i)))
            self._port_items.append(port)
        self.update()
        if scene is not None and isinstance(scene, QGraphicsScene):
            scene.update()


class _StubNode:
    def __init__(self, type_name: str, title: str, outputs: Sequence[StartOutputConfig]) -> None:
        self.type = type_name
        self.title = title
        self.inputs: list = []
        self.outputs = [
            type("Slot", (), {"name": o.name, "type": o.type, "link": None, "widget": None})()
            for o in outputs
        ]
