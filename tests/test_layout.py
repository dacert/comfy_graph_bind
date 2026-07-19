"""Tests for layout / reset behaviour."""

from __future__ import annotations

from PyQt5.QtCore import QPointF

from comfy_graph_bind import EditorConfig, GraphEditor, StartOutputConfig


def _editor(sample_graph):
    return GraphEditor(
        sample_graph,
        EditorConfig(
            workflow_name="sample",
            start_outputs=[StartOutputConfig("prompt", "STRING")],
        ),
    )


def test_reset_view_restores_zoom_and_position(sample_graph):
    editor = _editor(sample_graph)
    view = editor.view()
    view.scale(2.0, 2.0)
    node = editor.scene().get_node_item(1)
    original = QPointF(node.pos())
    node.setPos(QPointF(original.x() + 200, original.y() + 200))
    assert node.pos() != original
    editor.reset_view()
    assert node.pos() == original
    assert abs(view.transform().m11() - 1.0) < 1e-6


def test_reset_view_keeps_user_links(sample_graph):
    editor = _editor(sample_graph)
    prompt = editor.start_node().output_port(0)
    target = editor.scene().get_node_item(1).input_port(1)
    editor.scene().create_link(prompt.ref, target.ref)
    assert editor.get_result()["inputs"]
    editor.reset_view()
    assert editor.get_result()["inputs"]
