from __future__ import annotations

from enum import Enum
from typing import Any


class PortFilter(Enum):
    LINKED_ONLY = "linked_only"
    ALL_INPUTS = "all_inputs"
    ALL_INCLUDE_WIDGETS = "all_include_widgets"


def is_widget_slot(slot: Any) -> bool:
    return slot.widget is not None


def select_input_slots(node: Any, mode: PortFilter) -> list[Any]:
    if mode is PortFilter.LINKED_ONLY:
        return [s for s in node.inputs if s.link is not None and not is_widget_slot(s)]
    if mode is PortFilter.ALL_INPUTS:
        return [s for s in node.inputs if not is_widget_slot(s)]
    if mode is PortFilter.ALL_INCLUDE_WIDGETS:
        return list(node.inputs)
    msg = f"Unknown port filter: {mode!r}"
    raise ValueError(msg)
