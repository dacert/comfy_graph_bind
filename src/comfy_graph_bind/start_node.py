"""The special Start node.

The Start node is the only source of new links in the editor. It has no
inputs and an arbitrary number of user-defined outputs.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PyQt5.QtCore import QPointF, Qt
from PyQt5.QtWidgets import QGraphicsScene

from .layout import node_metrics
from .node_item import GraphNodeItem, build_node_outputs
from .port_item import PortItem, PortRef


@dataclass(frozen=True)
class StartOutputConfig:
    """Description of a single output on the Start node."""

    name: str
    type: str = "*"
    required: bool = False

    def label(self) -> str:
        suffix = " *" if self.required else ""
        return f"{self.name}{suffix} : {self.type}"


class StartNodeItem(GraphNodeItem):
    """A :class:`GraphNodeItem` with no inputs and configurable outputs."""

    START_NODE_ID = "__start_node__"
    START_POS = QPointF(-260, 0)

    def __init__(self, outputs: Sequence[StartOutputConfig], title: str = "Start") -> None:
        self._output_names: list[str] = [o.name for o in outputs]
        self._required_outputs: set[str] = {o.name for o in outputs if o.required}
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
        self._propagate_required_to_ports()
        self._refresh_output_labels()

    @property
    def output_names(self) -> list[str]:
        return list(self._output_names)

    @property
    def required_output_names(self) -> set[str]:
        return set(self._required_outputs)

    def required_output_label(self, name: str) -> str:
        return f"{name} *" if name in self._required_outputs else name

    def rebuild_outputs(self, outputs: Sequence[StartOutputConfig]) -> None:
        """Replace the current outputs and reposition the ports."""
        from .scene import GraphScene

        scene = self.scene()
        if isinstance(scene, GraphScene):
            scene.detach_links_for_node(self)
        self._port_items.clear()
        self._output_names = [o.name for o in outputs]
        self._required_outputs = {o.name for o in outputs if o.required}

        stub = _StubNode("Start", self.title, outputs)
        self._outputs = build_node_outputs(stub)
        output_labels = [
            self.required_output_label(o.name) if o.required else o.name for o in outputs
        ]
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
                required=o.required,
            )
            port = PortItem(ref)
            port.setParentItem(self)
            port.setPos(QPointF(self._metrics.width, self._metrics.port_y(i)))
            self._port_items.append(port)
        self.update()
        if isinstance(scene, QGraphicsScene):
            scene.update()

    def _propagate_required_to_ports(self) -> None:
        for port in self._port_items:
            ref = port.ref
            if ref.is_input:
                continue
            if ref.name in self._required_outputs and not ref.required:
                port.setData(
                    Qt.UserRole,
                    PortRef(
                        node_id=ref.node_id,
                        slot_index=ref.slot_index,
                        name=ref.name,
                        type=ref.type,
                        is_input=ref.is_input,
                        is_widget=ref.is_widget,
                        is_start=ref.is_start,
                        required=True,
                    ),
                )

    def _refresh_output_labels(self) -> None:
        for i, (_idx, _name, _type, _is_widget) in enumerate(self._outputs):
            if i < len(self._output_names):
                name = self._output_names[i]
                decorated = self.required_output_label(name)
                if decorated != _name:
                    self._outputs[i] = (i, decorated, _type, _is_widget)


class _StubNode:
    def __init__(self, type_name: str, title: str, outputs: Sequence[StartOutputConfig]) -> None:
        self.type = type_name
        self.title = title
        self.inputs: list = []
        self.outputs = [
            type("Slot", (), {"name": o.name, "type": o.type, "link": None, "widget": None})()
            for o in outputs
        ]
