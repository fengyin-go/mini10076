"""恢复供气领域服务：批准前逐条核对管段上的报警、复测与阀门，批准后一并放行。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class RestoreService(BaseModuleService):
    MODULE = "restore"
    ENTITY = "恢复单"
    OPERATION_TERM = "批准恢复"
    LIST_FIELDS = ["恢复单号", "管段编号", "恢复时间", "批准人", "备注"]
    REQUIRED_FIELDS = ["恢复单号", "管段编号", "恢复时间"]
    STATUS_ORDER = ["待批准", "已批准", "已撤回"]
    KEY_FIELD = "恢复单号"
    TRANSITIONS = {
        "批准恢复": (("待批准",), "已批准"),
        "撤回恢复": (("待批准", "已批准"), "已撤回"),
    }
    ABNORMAL_STATUSES = ("已撤回",)
    CLOSED_STATUSES = ("已批准", "已撤回")

    def before_create(self, values: dict[str, Any]) -> str | None:
        segment = links.record("segment", "管段编号", values.get("管段编号"))
        if segment is None:
            return f"管段 {values.get('管段编号')} 还没有登记"
        for row in links.restores_of_segment(values.get("管段编号")):
            if row.get("status") == "待批准":
                return f"管段 {values.get('管段编号')} 已有待批准的恢复单 {row.get('恢复单号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action != "批准恢复":
            return None
        blockers = links.restore_blockers(entry.get("管段编号"))
        if blockers:
            return f"管段 {entry.get('管段编号')} 还不能恢复供气：" + "；".join(blockers)
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        segment_code = entry.get("管段编号")
        if action == "批准恢复":
            links.move_status("segment", "管段编号", segment_code, "运行中")
            reopened = []
            for node in links.nodes_of_segment(segment_code):
                if node.get("status") in ("已隔离", "抢修中"):
                    links.move_status("node", "节点编号", node.get("节点编号"), "运行中")
                    reopened.append(node.get("节点编号"))
            served = []
            for notice in links.notices_of_segment(segment_code):
                if notice.get("status") != "已送达":
                    continue
                for consumer in links.consumers_in_scope(notice.get("通知范围")):
                    if consumer.get("status") == "临时停气":
                        links.move_status("consumer", "用户编号", consumer.get("用户编号"), "已恢复")
                        served.append(consumer.get("用户编号"))
            entry["备注"] = "已放行：" + "、".join(reopened + served) if reopened or served else "已放行"
            return
        if action == "撤回恢复":
            segment = links.record("segment", "管段编号", segment_code)
            if segment is not None and segment.get("status") == "运行中":
                links.move_status("segment", "管段编号", segment_code, "已停气")
                entry["备注"] = "撤回恢复，管段退回停气"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        nodes = [row.get("节点编号") for row in links.nodes_of_segment(entry.get("管段编号"))]
        return {"管段编号": links.text(entry.get("管段编号")), "节点编号": "、".join(nodes)}
