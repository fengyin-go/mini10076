"""管段台账领域服务：管段状态决定下游节点能否供气，停气会把运行中的节点一并隔离。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class SegmentService(BaseModuleService):
    MODULE = "segment"
    ENTITY = "管段"
    OPERATION_TERM = "停气隔离"
    LIST_FIELDS = ["管段编号", "起点节点", "终点节点", "管径", "管材", "备注"]
    REQUIRED_FIELDS = ["管段编号", "起点节点", "终点节点"]
    STATUS_ORDER = ["运行中", "已降压", "已停气", "已停用"]
    KEY_FIELD = "管段编号"
    TRANSITIONS = {
        "降压运行": (("运行中",), "已降压"),
        "停气隔离": (("运行中", "已降压"), "已停气"),
        "停用管段": (("运行中", "已降压", "已停气"), "已停用"),
    }
    ABNORMAL_STATUSES = ("已停气",)
    CLOSED_STATUSES = ("运行中", "已停用")

    def validate(self, values: dict[str, Any]) -> list[str]:
        problems = super().validate(values)
        start = links.text(values.get("起点节点"))
        if start and start == links.text(values.get("终点节点")):
            problems.append("终点节点")
        diameter = links.text(values.get("管径"))
        if diameter and (links.to_int(diameter) or 0) <= 0:
            problems.append("管径")
        return problems

    def before_create(self, values: dict[str, Any]) -> str | None:
        start, end = links.text(values.get("起点节点")), links.text(values.get("终点节点"))
        for row in links.rows_of("segment"):
            pair = {links.text(row.get("起点节点")), links.text(row.get("终点节点"))}
            if pair == {start, end}:
                return f"起止节点 {start} / {end} 已经登记在管段 {row.get('管段编号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        code = entry.get("管段编号")
        if action == "降压运行":
            for node in links.nodes_of_segment(code):
                leak = links.open_leak_of_node(node.get("节点编号"))
                if leak is not None and leak.get("status") in ("待派单", "已派单"):
                    return f"管段 {code} 下还有在办报警单 {leak.get('报警单号')}，不能直接降压"
        if action == "停用管段":
            for node in links.nodes_of_segment(code):
                if node.get("status") in ("运行中", "抢修中"):
                    return (
                        f"管段 {code} 下节点 {node.get('节点编号')} 仍在{node.get('status')}，"
                        "不能停用管段"
                    )
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "停气隔离":
            isolated = []
            for node in links.nodes_of_segment(entry.get("管段编号")):
                if node.get("status") == "运行中":
                    links.move_status("node", "节点编号", node.get("节点编号"), "已隔离")
                    isolated.append(node.get("节点编号"))
            if isolated:
                entry["备注"] = f"停气隔离连带隔离节点：{'、'.join(isolated)}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        nodes = [row.get("节点编号") for row in links.nodes_of_segment(entry.get("管段编号"))]
        return {"节点编号": "、".join(nodes)}
