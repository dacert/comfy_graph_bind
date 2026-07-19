from __future__ import annotations

import itertools
from collections.abc import Iterable
from typing import Any

from PyQt5.QtCore import QPointF, QRectF, Qt
from PyQt5.QtGui import QBrush, QColor, QPen, QTransform
from PyQt5.QtWidgets import (
    QGraphicsScene,
    QGraphicsSceneMouseEvent,
)

from .layout import node_metrics
from .link_item import LinkItem
from .node_item import GraphNodeItem, build_node_inputs, build_node_outputs, format_label
from .port_filter import PortFilter
from .port_item import PortItem, PortRef
from .start_node import StartNodeItem


class GraphScene(QGraphicsScene):
    def __init__(
        self,
        nodes: Iterable[GraphNodeItem],
        start_node: StartNodeItem,
        port_filter: PortFilter = PortFilter.LINKED_ONLY,
    ) -> None:
        super().__init__()
        self.setBackgroundBrush(QBrush(QColor("#121212")))
        self._port_filter = port_filter
        self._start_node = start_node
        self._node_items: dict[int | str, GraphNodeItem] = {}
        self._node_data: dict[int | str, Any] = {}
        self._links: dict[int, LinkItem] = {}
        self._link_id_counter = itertools.count(1)
        self._temp_link: LinkItem | None = None
        self._drag_source: PortItem | None = None
        self.addItem(start_node)
        for n in nodes:
            self.add_node_item(n)
        self.setSceneRect(self._compute_scene_rect())

    def port_filter(self) -> PortFilter:
        return self._port_filter

    def set_port_filter(self, mode: PortFilter) -> None:
        if mode is self._port_filter:
            return
        self._port_filter = mode
        self._rebuild_node_ports()

    def start_node(self) -> StartNodeItem:
        return self._start_node

    def node_items(self) -> list[GraphNodeItem]:
        return list(self._node_items.values())

    def get_node_item(self, node_id: int | str) -> GraphNodeItem | None:
        return self._node_items.get(node_id)

    def links(self) -> list[LinkItem]:
        return list(self._links.values())

    def add_node_item(self, item: GraphNodeItem, data: Any | None = None) -> None:
        self._node_items[item.node_id] = item
        if data is not None:
            self._node_data[item.node_id] = data
        self.addItem(item)

    def node_moved(self, _node: GraphNodeItem, new_scene_pos: QPointF) -> None:
        for link in self._links.values():
            if link.source.node_id == _node.node_id or link.target.node_id == _node.node_id:
                self._refresh_link(link, _node, new_scene_pos)

    def detach_links_for_node(self, node: GraphNodeItem) -> None:
        for link in list(self._links.values()):
            if link.source.node_id == node.node_id or link.target.node_id == node.node_id:
                self.removeItem(link)
                self._links.pop(link.link_id, None)

    def create_link(self, source: PortRef, target: PortRef) -> LinkItem | None:
        if source.is_input or not target.is_input:
            return None
        if source.node_id == target.node_id:
            return None
        if source.is_start:
            existing = self._find_link_for_start_output(source)
            if existing is not None:
                self.removeItem(existing)
                self._links.pop(existing.link_id, None)
            existing_on_target = self._find_start_link_for_target(target)
            if existing_on_target is not None:
                self.removeItem(existing_on_target)
                self._links.pop(existing_on_target.link_id, None)
        link_id = next(self._link_id_counter)
        link = LinkItem(link_id, source, target)
        self._links[link_id] = link
        self.addItem(link)
        self._refresh_link(link)
        return link

    def remove_link(self, link_id: int) -> None:
        link = self._links.pop(link_id, None)
        if link is not None:
            self.removeItem(link)

    def clear_user_links(self) -> None:
        for link in list(self._links.values()):
            if link.source.is_start:
                self.removeItem(link)
                self._links.pop(link.link_id, None)

    def mousePressEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        view = next(iter(self.views()), None)
        transform = view.transform() if view is not None else QTransform()
        item = self.itemAt(event.scenePos(), transform)
        if isinstance(item, PortItem) and not item.ref.is_input and item.ref.is_start:
            self._begin_link_drag(item, event.scenePos())
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._drag_source is not None and self._temp_link is not None:
            self._temp_link.set_endpoints(self._drag_source.scene_center(), event.scenePos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QGraphicsSceneMouseEvent) -> None:
        if self._drag_source is not None and self._temp_link is not None:
            view = next(iter(self.views()), None)
            transform = view.transform() if view is not None else QTransform()
            target_item = self.itemAt(event.scenePos(), transform)
            if isinstance(target_item, PortItem) and target_item.ref.is_input:
                self.create_link(self._drag_source.ref, target_item.ref)
            elif self._drag_source.ref.is_start:
                existing = self._find_link_for_start_output(self._drag_source.ref)
                if existing is not None:
                    self.removeItem(existing)
                    self._links.pop(existing.link_id, None)
            self._end_link_drag()
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def _begin_link_drag(self, port: PortItem, scene_pos: QPointF) -> None:
        self._drag_source = port
        temp = LinkItem(-1, port.ref, port.ref)
        temp.setPen(QPen(QColor("#3fb950"), 1.5, Qt.DashLine))
        self._temp_link = temp
        self.addItem(temp)
        self._temp_link.set_endpoints(port.scene_center(), scene_pos)

    def _end_link_drag(self) -> None:
        if self._temp_link is not None:
            self.removeItem(self._temp_link)
            self._temp_link = None
        self._drag_source = None

    def _refresh_link(
        self,
        link: LinkItem,
        moved_node: GraphNodeItem | None = None,
        moved_node_new_scene_pos: QPointF | None = None,
    ) -> None:
        src_item = self._find_port_item(link.source)
        dst_item = self._find_port_item(link.target)
        if src_item is None or dst_item is None:
            return
        if moved_node is not None and moved_node_new_scene_pos is not None:
            if link.source.node_id == moved_node.node_id:
                src_center = src_item.pos() + moved_node_new_scene_pos
            else:
                src_center = src_item.scene_center()
            if link.target.node_id == moved_node.node_id:
                dst_center = dst_item.pos() + moved_node_new_scene_pos
            else:
                dst_center = dst_item.scene_center()
        else:
            src_center = src_item.scene_center()
            dst_center = dst_item.scene_center()
        link.set_endpoints(src_center, dst_center)

    def _find_port_item(self, ref: PortRef) -> PortItem | None:
        if ref.is_start and not ref.is_input:
            for port in self._start_node.output_ports():
                if port.ref.slot_index == ref.slot_index:
                    return port
            return None
        node = self._node_items.get(ref.node_id)
        if node is None:
            return None
        if ref.is_input:
            return node.input_port(ref.slot_index)
        return node.output_port(ref.slot_index)

    def _find_link_for_start_output(self, source: PortRef) -> LinkItem | None:
        for link in self._links.values():
            if (
                link.source.is_start
                and link.source.node_id == source.node_id
                and link.source.slot_index == source.slot_index
            ):
                return link
        return None

    def _find_start_link_for_target(self, target: PortRef) -> LinkItem | None:
        for link in self._links.values():
            if (
                link.source.is_start
                and link.target.node_id == target.node_id
                and link.target.slot_index == target.slot_index
            ):
                return link
        return None

    def _find_link_for_target(self, target: PortRef) -> LinkItem | None:
        for link in self._links.values():
            if (
                link.target.node_id == target.node_id
                and link.target.slot_index == target.slot_index
            ):
                return link
        return None

    def _rebuild_node_ports(self) -> None:
        for node_item in self._node_items.values():
            data = self._node_data.get(node_item.node_id)
            for port in list(node_item.port_items):
                if port.parentItem() is node_item:
                    self.removeItem(port)
            node_item._port_items.clear()
            if data is not None:
                inputs = build_node_inputs(data, self._port_filter)
                outputs = build_node_outputs(data)
                node_item._inputs = inputs
                node_item._outputs = outputs
                in_labels = [format_label(name, is_widget) for _, name, _, is_widget in inputs]
                out_labels = [format_label(name, is_widget) for _, name, _, is_widget in outputs]
                metrics = node_metrics(
                    data,
                    input_count=len(inputs),
                    output_count=len(outputs),
                    input_labels=in_labels,
                    output_labels=out_labels,
                )
            else:
                metrics = node_item._metrics
            node_item._metrics = metrics
            node_item._build_ports()
            node_item.update()

    def _compute_scene_rect(self) -> QRectF:
        rect = self.itemsBoundingRect().adjusted(-200, -200, 200, 200)
        return QRectF(rect)
