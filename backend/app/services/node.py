"""管网节点领域服务：节点挂在管段上，隔离与抢修状态跟着管段和报警单走。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class NodeService(BaseModuleService):
    MODULE = "node"
    ENTITY = "管网节点"
    OPERATION_TERM = "隔离节点"
    LIST_FIELDS = ["节点编号", "节点名称", "所属管段", "节点类型", "责任人", "备注"]
    REQUIRED_FIELDS = ["节点编号", "节点名称", "所属管段"]
    STATUS_ORDER = ["运行中", "已隔离", "抢修中", "已停用"]
    KEY_FIELD = "节点编号"
    TRANSITIONS = {
        "隔离节点": (("运行中",), "已隔离"),
        "转入抢修": (("已隔离",), "抢修中"),
        "停用节点": (("运行中", "已隔离"), "已停用"),
    }
    ABNORMAL_STATUSES = ("已停用",)
    CLOSED_STATUSES = ("运行中", "已停用")

    def before_create(self, values: dict[str, Any]) -> str | None:
        segment = links.record("segment", "管段编号", values.get("所属管段"))
        if segment is None:
            return f"管段 {values.get('所属管段')} 还没有登记，无法挂靠节点"
        if segment.get("status") == "已停用":
            return f"管段 {values.get('所属管段')} 已停用，不能再挂新节点"
        name = links.text(values.get("节点名称"))
        for row in links.nodes_of_segment(values.get("所属管段")):
            if links.text(row.get("节点名称")) == name:
                return f"管段 {values.get('所属管段')} 下已经有同名节点 {name}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        code = entry.get("节点编号")
        leak = links.open_leak_of_node(code)
        if action == "隔离节点":
            if leak is not None:
                return f"节点 {code} 还有在办报警单 {leak.get('报警单号')}，先处置再隔离"
            return None
        if action == "转入抢修":
            if leak is None or leak.get("status") not in ("已派单", "已处置"):
                return f"节点 {code} 没有已派单的报警单，不能直接转入抢修"
            return None
        if action == "停用节点":
            if leak is not None:
                return f"节点 {code} 还有在办报警单 {leak.get('报警单号')}，不能停用"
            segment = links.record("segment", "管段编号", entry.get("所属管段"))
            if segment is None or segment.get("status") != "已停用":
                return f"所属管段 {entry.get('所属管段')} 还没有停用，节点不能单独停用"
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "隔离节点":
            segment = links.record("segment", "管段编号", entry.get("所属管段"))
            if segment is not None and segment.get("status") == "运行中":
                links.move_status("segment", "管段编号", entry.get("所属管段"), "已降压")
                entry["备注"] = f"隔离后管段 {entry.get('所属管段')} 转入降压运行"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        leak = links.open_leak_of_node(entry.get("节点编号"))
        return {
            "管段编号": links.text(entry.get("所属管段")),
            "报警单号": links.text(leak.get("报警单号")) if leak else "",
        }
