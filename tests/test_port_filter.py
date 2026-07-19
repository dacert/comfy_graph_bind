"""Tests for the :class:`PortFilter` strategy."""

from __future__ import annotations

from PyQt5.QtWidgets import QApplication

from comfy_graph_bind import EditorConfig, GraphEditor, PortFilter


def _ensure_qapp():
    return QApplication.instance() or QApplication([])  # noqa: F841


def test_linked_only_excludes_widgets(sample_graph):
    _ensure_qapp()
    editor = GraphEditor(
        sample_graph,
        EditorConfig(
            workflow_name="x",
            start_outputs=[],
            port_filter=PortFilter.LINKED_ONLY,
        ),
    )
    node = editor.scene().get_node_item(1)
    assert node is not None
    # KSampler has 3 linked inputs (model, positive, negative) and 1 widget (seed)
    assert len(node.input_ports()) == 3
    # no input port named 'seed'
    names = [p.ref.name for p in node.input_ports()]
    assert "seed" not in names


def test_all_inputs_includes_widgets(sample_graph):
    _ensure_qapp()
    editor = GraphEditor(
        sample_graph,
        EditorConfig(
            workflow_name="x",
            start_outputs=[],
            port_filter=PortFilter.ALL_INCLUDE_WIDGETS,
        ),
    )
    node = editor.scene().get_node_item(1)
    assert node is not None
    names = [p.ref.name for p in node.input_ports()]
    assert "seed" in names


def test_set_port_filter_via_api(sample_graph):
    _ensure_qapp()
    editor = GraphEditor(
        sample_graph,
        EditorConfig(
            workflow_name="x",
            start_outputs=[],
            port_filter=PortFilter.LINKED_ONLY,
        ),
    )
    node = editor.scene().get_node_item(1)
    assert node is not None
    base = len(node.input_ports())
    editor.set_port_filter(PortFilter.ALL_INCLUDE_WIDGETS)
    assert len(node.input_ports()) > base
