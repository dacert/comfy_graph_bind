"""Public high-level API: :class:`GraphEditor` and :class:`GraphEditorDialog`."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from PyQt5.QtCore import QPointF
from PyQt5.QtWidgets import (
    QAction,
    QApplication,
    QDialog,
    QDialogButtonBox,
    QMessageBox,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from .node_item import GraphNodeItem, build_node_inputs, build_node_outputs
from .port_filter import PortFilter
from .scene import GraphScene
from .start_node import StartNodeItem, StartOutputConfig
from .view import GraphView
from .workflow_parser import WorkflowGraph, WorkflowNode, _parse_node_id, parse_workflow_dict
from .workflow_parser import is_link as _is_api_link


@dataclass
class EditorConfig:
    workflow_name: str
    start_outputs: list[StartOutputConfig] = field(default_factory=list)
    start_node_title: str = "Start"
    port_filter: PortFilter = PortFilter.ALL_INCLUDE_WIDGETS


class GraphEditor:
    """Headless graph editor that owns the scene, view and start node.

    The editor does not create any top-level window on its own; host it
    inside your own widget or use :class:`GraphEditorDialog` for a
    pre-built modal experience.
    """

    def __init__(self, graph: WorkflowGraph, config: EditorConfig) -> None:
        self._graph = graph
        self._config = config
        self._app: QApplication | None = None
        self._ensure_qapp()
        self._start_node = StartNodeItem(config.start_outputs, title=config.start_node_title)
        self._scene = GraphScene([], self._start_node, port_filter=config.port_filter)
        self._view = GraphView(self._scene)
        self._node_items: dict[int | str, GraphNodeItem] = {}
        self._build_nodes(graph)

    @classmethod
    def from_api_workflow(
        cls,
        raw_api: dict,
        config: EditorConfig,
    ) -> GraphEditor:
        graph = parse_workflow_dict(raw_api)
        return cls(graph, config)

    def view(self) -> GraphView:
        return self._view

    def scene(self) -> GraphScene:
        return self._scene

    def start_node(self) -> StartNodeItem:
        return self._start_node

    def set_workflow_name(self, name: str) -> None:
        self._config.workflow_name = name

    def workflow_name(self) -> str:
        return self._config.workflow_name

    def set_start_node_title(self, title: str) -> None:
        self._config.start_node_title = title
        self._start_node.title = title
        self._start_node.update()
        self._scene.update_scene_rect()

    def start_node_title(self) -> str:
        return self._config.start_node_title

    def set_start_outputs(self, outputs: Sequence[StartOutputConfig]) -> None:
        self._config.start_outputs = list(outputs)
        self._start_node.rebuild_outputs(outputs)
        self._scene.update_scene_rect()

    def add_output(self, name: str, output_type: str = "*") -> None:
        new_output = StartOutputConfig(name=name, type=output_type)
        outputs = list(self._config.start_outputs) + [new_output]
        self.set_start_outputs(outputs)

    def remove_output(self, name: str) -> None:
        outputs = [o for o in self._config.start_outputs if o.name != name]
        self.set_start_outputs(outputs)

    def start_outputs(self) -> list[StartOutputConfig]:
        return list(self._config.start_outputs)

    def set_port_filter(self, mode: PortFilter) -> None:
        self._config.port_filter = mode
        self._scene.set_port_filter(mode)

    def port_filter(self) -> PortFilter:
        return self._config.port_filter

    def reset_view(self) -> None:
        for item in self._scene.node_items():
            item.reset_position()
        self._scene.update_scene_rect()
        self._view.reset_view()

    def get_result(self) -> dict:
        inputs: dict[str, dict[str, str]] = {}
        for link in self._scene.links():
            if not link.source.is_start:
                continue
            output_name = link.source.name
            inputs[output_name] = {
                "node_id": str(link.target.node_id),
                "property": link.target.name,
            }
        return {
            "workflow_name": self._config.workflow_name,
            "inputs": inputs,
        }

    def clear_user_links(self) -> None:
        self._scene.clear_user_links()

    def unwired_required_start_outputs(self) -> list:
        """Return the start-node output ports that are required but unwired."""
        return self._scene.unwired_required_start_outputs()

    def required_start_outputs_with_bad_links(self) -> list:
        """Return required start outputs that are unwired or wired to a missing target."""
        return self._scene.required_start_outputs_with_bad_links()

    def apply_start_output_errors(self) -> list:
        """Paint required ports with bad links red; clear the rest. Returns errored ports."""
        return self._scene.apply_start_output_errors()

    def _build_nodes(self, graph: WorkflowGraph) -> None:
        for node in graph.nodes:
            item = self._make_node_item(node, port_filter=self._config.port_filter)
            self._node_items[node.id] = item
            self._scene.add_node_item(item, data=node)
        self._create_existing_links(graph)
        self._scene.update_scene_rect()

    def _make_node_item(self, node: WorkflowNode, port_filter: PortFilter) -> GraphNodeItem:
        inputs = build_node_inputs(node, port_filter)
        outputs = build_node_outputs(node)
        x, y = node.pos[0], node.pos[1]
        pos = QPointF(float(x), float(y))
        return GraphNodeItem(
            node_id=node.id,
            type_name=node.type,
            title=node.title,
            pos=pos,
            original_pos=pos,
            inputs=inputs,
            outputs=outputs,
            is_start=False,
        )

    def _create_existing_links(self, graph: WorkflowGraph) -> None:
        for node in graph.nodes:
            for name, value in node.raw_inputs.items():
                if not _is_api_link(value):
                    continue
                src_id = _parse_node_id(str(value[0]))
                try:
                    src_idx = int(value[1])
                except (ValueError, TypeError):
                    continue
                if src_id not in self._node_items:
                    continue

                src_item = self._node_items[src_id]
                tgt_item = self._node_items.get(node.id)
                if tgt_item is None:
                    continue

                src_port = src_item.output_port(src_idx)
                if src_port is None:
                    continue

                tgt_port = None
                for p in tgt_item.input_ports():
                    if p.ref.name == name:
                        tgt_port = p
                        break
                if tgt_port is None:
                    continue

                self._scene.create_link(src_port.ref, tgt_port.ref)

    def _ensure_qapp(self) -> None:
        app = QApplication.instance()
        if app is None:
            app = QApplication([])
        assert isinstance(app, QApplication)
        self._app = app


class GraphEditorDialog(QDialog):
    """A :class:`QDialog` wrapper that hosts a :class:`GraphEditor`.

    The dialog is intended to be used as a form-like input: the caller
    optionally passes a previously obtained :meth:`editor_result` to
    preload the start-node links, shows the dialog modally and reads
    the new wiring back from :meth:`editor_result` once the user accepts.

    Parameters
    ----------
    graph:
        The workflow graph to display.
    config:
        Editor configuration.
    initial_result:
        Optional dict in the same shape as :meth:`GraphEditor.get_result`
        to preload the start-node links.
    parent:
        Optional parent widget.
    """

    def __init__(
        self,
        graph: WorkflowGraph,
        config: EditorConfig,
        initial_result: dict | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._editor = GraphEditor(graph, config)
        self.setWindowTitle(f"comfy_graph_bind \u2014 {config.workflow_name}")
        self.resize(1200, 800)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        toolbar = QToolBar("Main", self)
        zoom_in_act = QAction("Zoom in", toolbar)
        zoom_in_act.triggered.connect(self._editor.view().zoom_in)
        zoom_out_act = QAction("Zoom out", toolbar)
        zoom_out_act.triggered.connect(self._editor.view().zoom_out)
        reset_act = QAction("Reset view", toolbar)
        reset_act.triggered.connect(self._editor.reset_view)
        clear_act = QAction("Clear start links", toolbar)
        clear_act.triggered.connect(self._editor.clear_user_links)
        toolbar.addAction(zoom_in_act)
        toolbar.addAction(zoom_out_act)
        toolbar.addSeparator()
        toolbar.addAction(reset_act)
        toolbar.addAction(clear_act)
        layout.addWidget(toolbar)

        layout.addWidget(self._editor.view())

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self._on_ok)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        spacing = layout.spacing()
        layout.setContentsMargins(0, 0, spacing, spacing)

        if initial_result is not None:
            self._apply_initial_result(initial_result)
            self._editor.apply_start_output_errors()

    @classmethod
    def from_api_workflow(
        cls,
        raw_api: dict,
        config: EditorConfig,
        initial_result: dict | None = None,
        parent: QWidget | None = None,
    ) -> GraphEditorDialog:
        graph = parse_workflow_dict(raw_api)
        return cls(graph, config, initial_result=initial_result, parent=parent)

    def editor(self) -> GraphEditor:
        """Return the underlying :class:`GraphEditor` instance."""
        return self._editor

    def editor_result(self) -> dict | None:
        """Return the current wiring as a dict, or ``None`` if cancelled."""
        if self.result() != QDialog.Accepted:
            return None
        return self._editor.get_result()

    def _on_ok(self) -> None:
        self._editor.apply_start_output_errors()
        errored = self._editor.required_start_outputs_with_bad_links()
        if errored:
            names = ", ".join(sorted(p.ref.name for p in errored))
            QMessageBox.warning(
                self,
                "Missing required inputs",
                "The following required start-node outputs are not wired to a valid target:\n\n"
                f"  {names}\n\n"
                "Connect them to a target before accepting.",
            )
            return
        self.accept()

    def _apply_initial_result(self, initial: dict) -> None:
        if not isinstance(initial, dict):
            return
        inputs = initial.get("inputs") or {}
        if not isinstance(inputs, dict):
            return
        scene = self._editor.scene()
        start = self._editor.start_node()
        out_refs = {p.ref.name: p.ref for p in start.output_ports()}
        for name, target in inputs.items():
            src_ref = out_refs.get(name)
            if src_ref is None:
                continue
            if not isinstance(target, dict):
                continue
            node_id_raw = target.get("node_id")
            prop = target.get("property")
            if node_id_raw is None or prop is None:
                continue
            try:
                node_id: int | str = int(node_id_raw)
            except (TypeError, ValueError):
                node_id = node_id_raw
            node_item = scene.get_node_item(node_id)
            if node_item is None:
                continue
            tgt_port = next(
                (p for p in node_item.input_ports() if p.ref.name == prop),
                None,
            )
            if tgt_port is None:
                continue
            scene.create_link(src_ref, tgt_port.ref)
