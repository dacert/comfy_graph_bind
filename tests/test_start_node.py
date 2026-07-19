"""Tests for the Start node behaviour."""

from __future__ import annotations

from PyQt5.QtWidgets import QApplication

from comfy_graph_bind import EditorConfig, GraphEditor, StartOutputConfig


def _ensure_qapp():
    app = QApplication.instance() or QApplication([])
    return app


def test_start_node_has_only_outputs():
    _ensure_qapp()
    editor = GraphEditor(
        _fake_graph(),
        EditorConfig(workflow_name="x", start_outputs=[StartOutputConfig("a")]),
    )
    start = editor.start_node()
    assert start.input_ports() == []
    assert len(start.output_ports()) == 1


def test_add_and_remove_output():
    _ensure_qapp()
    editor = GraphEditor(
        _fake_graph(),
        EditorConfig(workflow_name="x", start_outputs=[]),
    )
    editor.add_output("foo", "INT")
    editor.add_output("bar", "STRING")
    assert editor.start_node().output_names == ["foo", "bar"]
    editor.remove_output("foo")
    assert editor.start_node().output_names == ["bar"]


def test_set_start_outputs_replaces_existing():
    _ensure_qapp()
    editor = GraphEditor(
        _fake_graph(),
        EditorConfig(workflow_name="x", start_outputs=[StartOutputConfig("a")]),
    )
    editor.set_start_outputs([StartOutputConfig("x"), StartOutputConfig("y")])
    assert editor.start_node().output_names == ["x", "y"]


def _fake_graph():
    from comfy_graph_bind.workflow_parser import WorkflowGraph

    return WorkflowGraph(nodes=[])
