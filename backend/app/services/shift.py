"""值班交接领域服务：提交时把在办报警单写进遗留事项，待派单没清完不能确认接班。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class ShiftService(BaseModuleService):
    MODULE = "shift"
    ENTITY = "值班交接单"
    OPERATION_TERM = "提交交接"
    LIST_FIELDS = ["交接单号", "班次名称", "交班人", "接班人", "遗留事项", "备注"]
    REQUIRED_FIELDS = ["交接单号", "班次名称", "交班人"]
    STATUS_ORDER = ["待交接", "已交接", "已确认", "已撤回"]
    KEY_FIELD = "交接单号"
    TRANSITIONS = {
        "提交交接": (("待交接",), "已交接"),
        "确认接班": (("已交接",), "已确认"),
        "撤回交接": (("待交接", "已交接"), "已撤回"),
    }
    ABNORMAL_STATUSES = ("已撤回",)
    CLOSED_STATUSES = ("已确认", "已撤回")

    def before_create(self, values: dict[str, Any]) -> str | None:
        if not links.text(values.get("接班人")):
            return "交接单必须写明接班人"
        if links.text(values.get("接班人")) == links.text(values.get("交班人")):
            return "接班人不能与交班人相同"
        for row in links.rows_of("shift"):
            if (
                links.text(row.get("班次名称")) == links.text(values.get("班次名称"))
                and row.get("status") in ("待交接", "已交接")
            ):
                return f"班次 {values.get('班次名称')} 已有未确认的交接单 {row.get('交接单号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "提交交接" and not links.text(entry.get("遗留事项")):
            return f"交接单 {entry.get('交接单号')} 没有遗留事项，不能提交"
        if action == "确认接班":
            pending = links.pending_leaks()
            if pending:
                codes = "、".join(row.get("报警单号") for row in pending[:3])
                return f"还有待派单的报警单 {codes}，接班前必须先派单"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action != "提交交接":
            return
        open_codes = [
            row.get("报警单号")
            for row in links.rows_of("leak")
            if row.get("status") in ("待派单", "已派单")
        ]
        if open_codes:
            entry["遗留事项"] = (
                links.text(entry.get("遗留事项")) + f"；在办报警：{'、'.join(open_codes)}"
            ).strip("；")

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {"交班人": links.text(entry.get("交班人"))}
