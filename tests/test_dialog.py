"""Tests for :class:`GraphEditorDialog`."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from PyQt5.QtWidgets import QDialog, QToolBar

from comfy_graph_bind import EditorConfig, GraphEditorDialog, StartOutputConfig


def _make_dialog(
    sample_graph,
    outputs,
    *,
    initial_result=None,
):
    cfg = EditorConfig(
        workflow_name="sample",
        start_outputs=outputs,
    )
    return GraphEditorDialog(sample_graph, cfg, initial_result=initial_result)


def test_dialog_preloads_links_from_initial_result(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING")],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "positive"}},
        },
    )
    qtbot.addWidget(dialog)
    scene = dialog.editor().scene()
    start_links = [lnk for lnk in scene.links() if lnk.source.is_start]
    assert len(start_links) == 1
    assert start_links[0].source.name == "prompt"
    assert start_links[0].target.node_id == 1
    assert start_links[0].target.name == "positive"
    dialog.accept()
    result = dialog.editor_result()
    assert result is not None
    assert result["inputs"]["prompt"] == {"node_id": "1", "property": "positive"}


def test_dialog_editor_result_is_none_when_rejected(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING")],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "positive"}},
        },
    )
    qtbot.addWidget(dialog)
    dialog.reject()
    assert dialog.editor_result() is None


def test_dialog_ignores_unresolvable_entries(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING"), StartOutputConfig("seed", "INT")],
        initial_result={
            "workflow_name": "sample",
            "inputs": {
                "prompt": {"node_id": "1", "property": "positive"},
                "seed": {"node_id": "1", "property": "model"},
                "image": {"node_id": "1", "property": "model"},
                "unknown": {"node_id": "1", "property": "positive"},
                "missing-node": {"node_id": "9999", "property": "model"},
                "missing-prop": {"node_id": "1", "property": "does-not-exist"},
            },
        },
    )
    qtbot.addWidget(dialog)
    scene = dialog.editor().scene()
    start_links = [lnk for lnk in scene.links() if lnk.source.is_start]
    start_names = sorted(lnk.source.name for lnk in start_links)
    assert start_names == ["prompt", "seed"]


def test_dialog_without_initial_result_has_no_user_links(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING")],
        initial_result=None,
    )
    qtbot.addWidget(dialog)
    start_links = [lnk for lnk in dialog.editor().scene().links() if lnk.source.is_start]
    assert start_links == []
    dialog.accept()
    assert dialog.editor_result() == {"workflow_name": "sample", "inputs": {}}


def test_dialog_from_api_workflow(qtbot, tmp_path):
    import json

    from comfy_graph_bind.workflow_parser import parse_workflow_json

    wf = {
        "1": {
            "_meta": {"title": "KSampler"},
            "class_type": "KSampler",
            "inputs": {"model": ["2", 0], "seed": 42},
        },
        "2": {
            "_meta": {"title": "Loader"},
            "class_type": "CheckpointLoaderSimple",
            "inputs": {"ckpt_name": "x.safetensors"},
        },
    }
    p = tmp_path / "wf.json"
    p.write_text(json.dumps(wf))

    # parse_workflow_json needs a real file path on disk; do the same here.
    graph = parse_workflow_json(p)

    dialog = GraphEditorDialog(
        graph,
        EditorConfig(
            workflow_name="wf",
            start_outputs=[StartOutputConfig("prompt", "STRING")],
        ),
        initial_result={
            "workflow_name": "wf",
            "inputs": {"prompt": {"node_id": "1", "property": "model"}},
        },
    )
    qtbot.addWidget(dialog)
    dialog.accept()
    result = dialog.editor_result()
    assert result is not None
    assert result["workflow_name"] == "wf"
    assert result["inputs"]["prompt"] == {"node_id": "1", "property": "model"}


@pytest.mark.parametrize("bad", [None, [], "string", 42])
def test_dialog_initial_result_with_invalid_shape_does_not_crash(qtbot, sample_graph, bad):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING")],
        initial_result=bad,
    )
    qtbot.addWidget(dialog)
    start_links = [lnk for lnk in dialog.editor().scene().links() if lnk.source.is_start]
    assert start_links == []


def _toolbar_actions(dialog):
    toolbars = dialog.findChildren(QToolBar)
    assert toolbars, "GraphEditorDialog should expose a QToolBar"
    toolbar = toolbars[0]
    return [a.text() for a in toolbar.actions() if a.text()]


def test_dialog_has_toolbar_actions(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING")],
    )
    qtbot.addWidget(dialog)
    labels = _toolbar_actions(dialog)
    assert "Zoom in" in labels
    assert "Zoom out" in labels
    assert "Reset view" in labels
    assert "Clear start links" in labels


def test_dialog_clear_links_action_wires_to_editor(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING")],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "positive"}},
        },
    )
    qtbot.addWidget(dialog)
    assert dialog.editor().get_result()["inputs"]
    toolbar = dialog.findChildren(QToolBar)[0]
    clear = next(a for a in toolbar.actions() if a.text() == "Clear start links")
    clear.trigger()
    assert dialog.editor().get_result()["inputs"] == {}


def test_dialog_marks_unwired_required_ports_on_load(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("seed", "INT", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "positive"}},
        },
    )
    qtbot.addWidget(dialog)
    prompt = dialog.editor().start_node().output_port(0)
    seed = dialog.editor().start_node().output_port(1)
    assert not prompt._has_error
    assert seed._has_error


def test_dialog_clears_errors_once_all_required_wired(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("seed", "INT", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {
                "prompt": {"node_id": "1", "property": "positive"},
                "seed": {"node_id": "1", "property": "seed"},
            },
        },
    )
    qtbot.addWidget(dialog)
    prompt = dialog.editor().start_node().output_port(0)
    seed = dialog.editor().start_node().output_port(1)
    assert not prompt._has_error
    assert not seed._has_error


def test_dialog_ok_blocks_when_required_missing(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("seed", "INT", required=True),
        ],
        initial_result=None,
    )
    qtbot.addWidget(dialog)
    with patch("comfy_graph_bind.api.QMessageBox.warning") as warn:
        dialog._on_ok()
    assert warn.called
    assert dialog.result() != QDialog.Accepted
    assert dialog.editor_result() is None


def test_dialog_ok_accepts_when_all_required_wired(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("seed", "INT", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {
                "prompt": {"node_id": "1", "property": "positive"},
                "seed": {"node_id": "1", "property": "seed"},
            },
        },
    )
    qtbot.addWidget(dialog)
    with patch("comfy_graph_bind.api.QMessageBox.warning") as warn:
        dialog._on_ok()
    assert not warn.called
    assert dialog.result() == QDialog.Accepted
    result = dialog.editor_result()
    assert result is not None
    assert set(result["inputs"].keys()) == {"prompt", "seed"}


def test_dialog_ok_accepts_when_no_required_outputs(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [StartOutputConfig("prompt", "STRING")],
        initial_result=None,
    )
    qtbot.addWidget(dialog)
    with patch("comfy_graph_bind.api.QMessageBox.warning") as warn:
        dialog._on_ok()
    assert not warn.called
    assert dialog.result() == QDialog.Accepted


def test_unwired_required_helper_returns_only_required(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("negative", "STRING"),
            StartOutputConfig("seed", "INT", required=True),
        ],
        initial_result=None,
    )
    qtbot.addWidget(dialog)
    scene = dialog.editor().scene()
    missing = scene.unwired_required_start_outputs()
    names = sorted(p.ref.name for p in missing)
    assert names == ["prompt", "seed"]


def test_unwired_required_helper_after_partial_wiring(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("seed", "INT", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "positive"}},
        },
    )
    qtbot.addWidget(dialog)
    scene = dialog.editor().scene()
    missing = scene.unwired_required_start_outputs()
    names = [p.ref.name for p in missing]
    assert names == ["seed"]


def test_dialog_does_not_mark_required_red_on_open_without_initial_result(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("seed", "INT", required=True),
        ],
        initial_result=None,
    )
    qtbot.addWidget(dialog)
    prompt = dialog.editor().start_node().output_port(0)
    seed = dialog.editor().start_node().output_port(1)
    assert not prompt._has_error
    assert not seed._has_error


def test_dialog_marks_required_red_on_load_when_target_missing_in_graph(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "does-not-exist"}},
        },
    )
    qtbot.addWidget(dialog)
    prompt = dialog.editor().start_node().output_port(0)
    assert prompt._has_error


def test_dialog_clears_error_after_valid_link_replaces_bad_one(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "does-not-exist"}},
        },
    )
    qtbot.addWidget(dialog)
    scene = dialog.editor().scene()
    start = dialog.editor().start_node()
    prompt = start.output_port(0)
    assert prompt._has_error

    target_node = scene.get_node_item(1)
    valid_port = next(p for p in target_node.input_ports() if p.ref.name == "positive")
    scene.create_link(prompt.ref, valid_port.ref)
    assert not prompt._has_error


def test_dialog_turns_red_after_required_link_removed(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "positive"}},
        },
    )
    qtbot.addWidget(dialog)
    scene = dialog.editor().scene()
    start = dialog.editor().start_node()
    prompt = start.output_port(0)
    assert not prompt._has_error

    start_links = [lnk for lnk in scene.links() if lnk.source.is_start]
    assert len(start_links) == 1
    scene.remove_link(start_links[0].link_id)
    assert prompt._has_error


def test_required_with_bad_links_helper_resolves_targets(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
            StartOutputConfig("seed", "INT", required=True),
            StartOutputConfig("negative", "STRING"),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {
                "prompt": {"node_id": "1", "property": "positive"},
                "seed": {"node_id": "1", "property": "does-not-exist"},
                "negative": {"node_id": "1", "property": "negative"},
            },
        },
    )
    qtbot.addWidget(dialog)
    scene = dialog.editor().scene()
    bad = scene.required_start_outputs_with_bad_links()
    bad_names = sorted(p.ref.name for p in bad)
    assert bad_names == ["seed"]


def test_dialog_clear_links_turns_required_red(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "positive"}},
        },
    )
    qtbot.addWidget(dialog)
    prompt = dialog.editor().start_node().output_port(0)
    assert not prompt._has_error
    dialog.editor().clear_user_links()
    assert prompt._has_error


def test_dialog_ok_blocks_when_required_linked_to_missing_target(qtbot, sample_graph):
    dialog = _make_dialog(
        sample_graph,
        [
            StartOutputConfig("prompt", "STRING", required=True),
        ],
        initial_result={
            "workflow_name": "sample",
            "inputs": {"prompt": {"node_id": "1", "property": "does-not-exist"}},
        },
    )
    qtbot.addWidget(dialog)
    with patch("comfy_graph_bind.api.QMessageBox.warning") as warn:
        dialog._on_ok()
    assert warn.called
    assert dialog.result() != QDialog.Accepted
    assert dialog.editor_result() is None
