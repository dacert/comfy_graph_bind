from __future__ import annotations

import json
import pathlib
from collections import defaultdict, deque
from dataclasses import dataclass, field
from typing import Any


@dataclass
class Slot:
    name: str
    type: str = "*"
    link: int | None = None
    widget: Any | None = None


@dataclass
class WorkflowNode:
    id: int | str
    type: str
    title: str
    pos: list[float]
    inputs: list[Slot]
    outputs: list[Slot | None]
    raw_inputs: dict[str, Any] = field(default_factory=dict)


@dataclass
class WorkflowGraph:
    nodes: list[WorkflowNode] = field(default_factory=list)
    original_api: dict[str, Any] = field(default_factory=dict)


def parse_workflow_json(path: str | pathlib.Path) -> WorkflowGraph:
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    return _parse_workflow_dict(data)


def parse_workflow_dict(data: dict) -> WorkflowGraph:
    return _parse_workflow_dict(data)


def _parse_workflow_dict(data: dict) -> WorkflowGraph:
    if not isinstance(data, dict):
        raise TypeError(f"Expected a dict, got {type(data).__name__}")

    raw_inputs_map: dict[int | str, dict[str, Any]] = {}

    for node_id_str, node_data in data.items():
        node_id = _parse_node_id(node_id_str)
        raw_inputs_map[node_id] = dict(node_data.get("inputs", {}))

    output_refs: dict[int | str, set[int]] = defaultdict(set)
    for _node_id, node_inputs in raw_inputs_map.items():
        for value in node_inputs.values():
            if is_link(value):
                src_id, src_idx = _parse_link(value)
                if src_id in raw_inputs_map:
                    output_refs[src_id].add(src_idx)

    nodes: list[WorkflowNode] = []
    for node_id_str, node_data in data.items():
        node_id = _parse_node_id(node_id_str)
        class_type = node_data.get("class_type", "Unknown")
        meta = node_data.get("_meta", {})
        title = meta.get("title", class_type)
        node_inputs = node_data.get("inputs", {})

        input_slots: list[Slot] = []
        for name, value in node_inputs.items():
            if is_link(value):
                slot = Slot(name=name, type="*", link=1, widget=None)
            else:
                slot = Slot(name=name, type=type(value).__name__, link=None, widget=value)
            input_slots.append(slot)

        used_outputs = output_refs.get(node_id, set())
        output_slots: list[Slot | None] = []
        if used_outputs:
            max_idx = max(used_outputs)
            output_slots = [None] * (max_idx + 1)
            for idx in sorted(used_outputs):
                output_slots[idx] = Slot(name=f"output_{idx}", type="*")
        else:
            output_slots.append(Slot(name="output", type="*"))

        nodes.append(
            WorkflowNode(
                id=node_id,
                type=class_type,
                title=title,
                pos=[0.0, 0.0],
                inputs=input_slots,
                outputs=output_slots,
                raw_inputs=node_inputs,
            )
        )

    _auto_layout(nodes, raw_inputs_map)
    return WorkflowGraph(nodes=nodes, original_api=data)


def _parse_node_id(s: str) -> int | str:
    try:
        return int(s)
    except ValueError:
        return s


def is_link(value: Any) -> bool:
    return (
        isinstance(value, list)
        and len(value) == 2
        and isinstance(value[0], (int, str))
        and isinstance(value[1], (int, str))
    )


def _parse_link(value: list) -> tuple[int | str, int]:
    return _parse_node_id(str(value[0])), int(value[1])


def _auto_layout(
    nodes: list[WorkflowNode],
    raw_inputs_map: dict[int | str, dict[str, Any]],
) -> None:
    if not nodes:
        return

    node_ids = {n.id for n in nodes}

    deps: dict[int | str, set[int | str]] = {nid: set() for nid in node_ids}
    consumers: dict[int | str, set[int | str]] = defaultdict(set)

    for nid, n_inputs in raw_inputs_map.items():
        if nid not in node_ids:
            continue
        for value in n_inputs.values():
            if is_link(value):
                src_id, _ = _parse_link(value)
                if src_id in node_ids:
                    deps[nid].add(src_id)
                    consumers[src_id].add(nid)

    in_degree = {nid: len(deps[nid]) for nid in node_ids}
    queue = deque([nid for nid, deg in in_degree.items() if deg == 0])

    layers: dict[int | str, int] = {}
    topo_order: list[int | str] = []

    for nid in queue:
        layers[nid] = 0
        topo_order.append(nid)

    while queue:
        nid = queue.popleft()
        for consumer in consumers[nid]:
            in_degree[consumer] -= 1
            if in_degree[consumer] == 0:
                queue.append(consumer)
                topo_order.append(consumer)
                dep_layers = [layers[d] for d in deps[consumer] if d in layers]
                layers[consumer] = max(dep_layers) + 1 if dep_layers else 0

    max_layer = max(layers.values()) if layers else -1
    for nid in node_ids:
        if nid not in layers:
            max_layer += 1
            layers[nid] = max_layer

    layer_groups: dict[int, list[int | str]] = defaultdict(list)
    for nid in topo_order:
        layer_groups[layers[nid]].append(nid)
    for nid in node_ids:
        if nid not in topo_order:
            layer_groups[layers[nid]].append(nid)

    node_map = {n.id: n for n in nodes}
    for layer, nids in layer_groups.items():
        for i, nid in enumerate(nids):
            if nid in node_map:
                node_map[nid].pos = [layer * 350.0, i * 180.0]
