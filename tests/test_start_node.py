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


def test_required_flag_defaults_to_false():
    _ensure_qapp()
    cfg = StartOutputConfig("prompt", "STRING")
    assert cfg.required is False
    assert cfg.label() == "prompt : STRING"


def test_required_flag_renders_star_in_label():
    _ensure_qapp()
    cfg = StartOutputConfig("prompt", "STRING", required=True)
    assert cfg.required is True
    assert cfg.label() == "prompt * : STRING"


def test_start_node_required_names_exposed():
    _ensure_qapp()
    editor = GraphEditor(
        _fake_graph(),
        EditorConfig(
            workflow_name="x",
            start_outputs=[
                StartOutputConfig("a", required=True),
                StartOutputConfig("b"),
                StartOutputConfig("c", required=True),
            ],
        ),
    )
    assert editor.start_node().required_output_names == {"a", "c"}


def test_rebuild_outputs_preserves_required_flag():
    _ensure_qapp()
    editor = GraphEditor(
        _fake_graph(),
        EditorConfig(workflow_name="x", start_outputs=[StartOutputConfig("a")]),
    )
    editor.set_start_outputs([
        StartOutputConfig("x", required=True),
        StartOutputConfig("y"),
    ])
    assert editor.start_node().required_output_names == {"x"}


def test_required_label_appears_in_node_outputs():
    _ensure_qapp()
    editor = GraphEditor(
        _fake_graph(),
        EditorConfig(
            workflow_name="x",
            start_outputs=[StartOutputConfig("prompt", "STRING", required=True)],
        ),
    )
    start = editor.start_node()
    (_idx, name, _type, _is_widget) = start._outputs[0]
    assert name == "prompt *"
