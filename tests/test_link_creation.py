"""Tests for the drag-to-link interaction (using :mod:`pytest_qt`)."""

from __future__ import annotations

from PyQt5.QtCore import Qt

from comfy_graph_bind import EditorConfig, GraphEditor, PortFilter, StartOutputConfig

Qt_LeftButton = Qt.LeftButton
Qt_NoModifier = Qt.NoModifier


def _make_editor(qtbot, sample_graph):
    editor = GraphEditor(
        sample_graph,
        EditorConfig(
            workflow_name="sample",
            start_outputs=[StartOutputConfig("prompt", "STRING"), StartOutputConfig("seed", "INT")],
        ),
    )
    qtbot.addWidget(editor.view())
    return editor


def test_create_link_via_scene_api(qtbot, sample_graph):
    editor = _make_editor(qtbot, sample_graph)
    prompt = editor.start_node().output_port(0)
    target_node = editor.scene().get_node_item(1)
    target_port = target_node.input_port(1)
    link = editor.scene().create_link(prompt.ref, target_port.ref)
    assert link is not None
    assert link.source.is_start
    assert link.target.node_id == 1


def test_start_output_replaces_previous_link(qtbot, sample_graph):
    editor = _make_editor(qtbot, sample_graph)
    initial_count = len(editor.scene().links())
    prompt = editor.start_node().output_port(0)
    target_node = editor.scene().get_node_item(1)
    port_a = target_node.input_port(1)
    port_b = target_node.input_port(2)
    link_a = editor.scene().create_link(prompt.ref, port_a.ref)
    assert link_a is not None
    assert len(editor.scene().links()) == initial_count + 1
    link_b = editor.scene().create_link(prompt.ref, port_b.ref)
    assert link_b is not None
    assert len(editor.scene().links()) == initial_count + 1
    assert editor.get_result()["inputs"]["prompt"]["property"] == "negative"


def test_drag_from_start_output_creates_link(qtbot, sample_graph):
    editor = _make_editor(qtbot, sample_graph)
    view = editor.view()
    view.show()
    qtbot.waitExposed(view)
    prompt = editor.start_node().output_port(0)
    src_pos = prompt.scene_center()
    target_port = editor.scene().get_node_item(1).input_port(1)
    target_pos = target_port.scene_center()
    qtbot.mousePress(view.viewport(), Qt_LeftButton, Qt_NoModifier, view.mapFromScene(src_pos))
    qtbot.mouseMove(view.viewport(), view.mapFromScene(target_pos))
    qtbot.mouseRelease(view.viewport(), Qt_LeftButton, Qt_NoModifier, view.mapFromScene(target_pos))
    qtbot.wait(50)
    result = editor.get_result()
    assert "prompt" in result["inputs"]


def test_different_start_output_replaces_on_same_target(qtbot, sample_graph):
    editor = _make_editor(qtbot, sample_graph)
    initial_count = len(editor.scene().links())
    output_a = editor.start_node().output_port(0)
    output_b = editor.start_node().output_port(1)
    target_node = editor.scene().get_node_item(1)
    target_port = target_node.input_port(1)
    link_a = editor.scene().create_link(output_a.ref, target_port.ref)
    assert link_a is not None
    assert len(editor.scene().links()) == initial_count + 1
    link_b = editor.scene().create_link(output_b.ref, target_port.ref)
    assert link_b is not None
    assert len(editor.scene().links()) == initial_count + 1
    result = editor.get_result()
    assert "prompt" not in result["inputs"]
    assert "seed" in result["inputs"]


def test_link_to_widget_input(qtbot, sample_graph):
    editor = _make_editor(qtbot, sample_graph)
    editor.set_port_filter(PortFilter.ALL_INCLUDE_WIDGETS)
    prompt = editor.start_node().output_port(0)
    target_node = editor.scene().get_node_item(1)
    widget_port = next(p for p in target_node.input_ports() if p.ref.is_widget)
    link = editor.scene().create_link(prompt.ref, widget_port.ref)
    assert link is not None
    assert link.target.is_widget
