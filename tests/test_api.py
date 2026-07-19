"""Tests for the public :class:`GraphEditor` API."""

from __future__ import annotations

from comfy_graph_bind import EditorConfig, GraphEditor, StartOutputConfig


def _make_editor(graph, outputs, port_filter=None):
    cfg = EditorConfig(
        workflow_name="sample",
        start_outputs=outputs,
    )
    if port_filter is not None:
        cfg.port_filter = port_filter
    return GraphEditor(graph, cfg)


def test_editor_creates_with_start_node(sample_graph):
    editor = _make_editor(sample_graph, [StartOutputConfig("prompt", "STRING")])
    assert editor.start_node() is not None
    assert editor.start_node().output_names == ["prompt"]


def test_get_result_is_empty_when_no_links(sample_graph):
    editor = _make_editor(sample_graph, [StartOutputConfig("prompt", "STRING")])
    result = editor.get_result()
    assert result == {"workflow_name": "sample", "inputs": {}}


def test_get_result_after_wiring(sample_graph):
    editor = _make_editor(
        sample_graph,
        [StartOutputConfig("prompt", "STRING"), StartOutputConfig("seed", "INT")],
    )
    prompt_port = editor.start_node().output_port(0)
    seed_port = editor.start_node().output_port(1)
    ksampler = editor.scene().get_node_item(1)
    assert ksampler is not None and prompt_port is not None and seed_port is not None
    # KSampler inputs: 0=model, 1=positive, 2=negative, 3=seed (widget)
    target = ksampler.input_port(1)
    assert target is not None
    editor.scene().create_link(prompt_port.ref, target.ref)
    result = editor.get_result()
    assert result["workflow_name"] == "sample"
    assert result["inputs"]["prompt"] == {"node_id": "1", "property": "positive"}


def test_set_start_outputs_rebuilds_node(sample_graph):
    editor = _make_editor(sample_graph, [StartOutputConfig("a", "STRING")])
    editor.set_start_outputs([StartOutputConfig("x", "STRING"), StartOutputConfig("y", "INT")])
    assert editor.start_node().output_names == ["x", "y"]


def test_set_workflow_name(sample_graph):
    editor = _make_editor(sample_graph, [])
    editor.set_workflow_name("renamed.json")
    assert editor.get_result()["workflow_name"] == "renamed.json"


def test_clear_user_links(sample_graph):
    editor = _make_editor(sample_graph, [StartOutputConfig("p", "STRING")])
    ksampler = editor.scene().get_node_item(1)
    prompt = editor.start_node().output_port(0)
    editor.scene().create_link(prompt.ref, ksampler.input_port(1).ref)
    assert editor.get_result()["inputs"] != {}
    editor.clear_user_links()
    assert editor.get_result()["inputs"] == {}
