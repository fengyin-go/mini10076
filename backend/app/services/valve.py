"""阀门台账领域服务：关阀会把所属管段带入降压，检修中的阀门会挡住恢复供气。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class ValveService(BaseModuleService):
    MODULE = "valve"
    ENTITY = "阀门"
    OPERATION_TERM = "关闭阀门"
    LIST_FIELDS = ["阀门编号", "所属管段", "阀门类型", "开度状态", "责任人", "备注"]
    REQUIRED_FIELDS = ["阀门编号", "所属管段", "阀门类型"]
    STATUS_ORDER = ["开启", "关闭", "检修中", "已停用"]
    KEY_FIELD = "阀门编号"
    TRANSITIONS = {
        "关闭阀门": (("开启",), "关闭"),
        "转入检修": (("开启", "关闭"), "检修中"),
        "停用阀门": (("开启", "关闭", "检修中"), "已停用"),
    }
    ABNORMAL_STATUSES = ("检修中",)
    CLOSED_STATUSES = ("开启", "已停用")

    def before_create(self, values: dict[str, Any]) -> str | None:
        segment = links.record("segment", "管段编号", values.get("所属管段"))
        if segment is None:
            return f"管段 {values.get('所属管段')} 还没有登记，阀门无处挂靠"
        if segment.get("status") == "已停用":
            return f"管段 {values.get('所属管段')} 已停用，不能再装阀门"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        segment_code = entry.get("所属管段")
        segment = links.record("segment", "管段编号", segment_code)
        if segment is None:
            return f"管段 {segment_code} 不存在"
        if action == "关闭阀门" and segment.get("status") == "已停用":
            return f"管段 {segment_code} 已停用，阀门无需再关"
        if action == "转入检修":
            for node in links.nodes_of_segment(segment_code):
                leak = links.open_leak_of_node(node.get("节点编号"))
                if leak is not None and leak.get("status") in ("待派单", "已派单"):
                    return f"管段 {segment_code} 下还有在办报警单 {leak.get('报警单号')}，阀门不能转入检修"
        if action == "停用阀门" and segment.get("status") != "已停用":
            return f"管段 {segment_code} 还没有停用，阀门不能单独停用"
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action != "关闭阀门":
            return
        segment = links.record("segment", "管段编号", entry.get("所属管段"))
        if segment is not None and segment.get("status") == "运行中":
            links.move_status("segment", "管段编号", segment.get("管段编号"), "已降压")
            entry["备注"] = f"关阀后管段 {segment.get('管段编号')} 转入降压运行"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {"管段编号": links.text(entry.get("所属管段"))}
