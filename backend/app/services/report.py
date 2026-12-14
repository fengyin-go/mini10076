"""处置报告领域服务：审核通过才允许关闭报警，并同时补一张处置追溯。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class ReportService(BaseModuleService):
    MODULE = "report"
    ENTITY = "报告"
    OPERATION_TERM = "审核通过"
    LIST_FIELDS = ["报告编号", "报警单号", "报告类型", "编制人", "审核人", "备注"]
    REQUIRED_FIELDS = ["报告编号", "报警单号", "报告类型"]
    STATUS_ORDER = ["草稿", "已提交", "已审核", "已退回"]
    KEY_FIELD = "报告编号"
    TRANSITIONS = {
        "提交报告": (("草稿", "已退回"), "已提交"),
        "审核通过": (("已提交",), "已审核"),
        "退回报告": (("已提交",), "已退回"),
    }
    ABNORMAL_STATUSES = ("已退回",)
    CLOSED_STATUSES = ("已审核",)

    def before_create(self, values: dict[str, Any]) -> str | None:
        leak = links.record("leak", "报警单号", values.get("报警单号"))
        if leak is None:
            return f"报警单 {values.get('报警单号')} 还没有登记"
        for row in links.reports_of_leak(values.get("报警单号")):
            if links.text(row.get("报告类型")) == links.text(values.get("报告类型")) and row.get(
                "status"
            ) != "已退回":
                return f"报警单 {values.get('报警单号')} 已有同类型报告 {row.get('报告编号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "提交报告" and not links.text(entry.get("编制人")):
            return f"报告 {entry.get('报告编号')} 没有编制人，不能提交"
        if action == "审核通过":
            reviewer = links.text(values.get("审核人")) or links.text(entry.get("审核人"))
            if not reviewer:
                return "审核通过必须写明审核人"
            if reviewer == links.text(entry.get("编制人")):
                return "审核人不能与编制人相同"
            leak = links.record("leak", "报警单号", entry.get("报警单号"))
            if leak is None or leak.get("status") != "已处置":
                return f"报警单 {entry.get('报警单号')} 还没有确认处置，报告不能审核通过"
            if links.open_escalation_of_leak(entry.get("报警单号")) is not None:
                return f"报警单 {entry.get('报警单号')} 还有在办升级单，报告不能审核通过"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "审核通过" and links.text(values.get("审核人")):
            entry["审核人"] = links.text(values.get("审核人"))

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action != "审核通过":
            return
        leak_code = entry.get("报警单号")
        links.move_status("leak", "报警单号", leak_code, "已关闭")
        if any(row.get("status") != "已作废" for row in links.traces_of_leak(leak_code)):
            return
        orders = links.dispatches_of_leak(leak_code)
        order_code = orders[0].get("派单号") if orders else ""
        code = links.free_code("trace", "追溯编号", "TRAC", links.text(leak_code).split("-")[-1])
        links.append_record(
            "trace",
            "待生成",
            追溯编号=code,
            报警单号=leak_code,
            派单号=order_code,
            生成时间="",
            备注=f"由报告 {entry.get('报告编号')} 审核通过带出",
        )
        entry["备注"] = f"审核通过，报警单 {leak_code} 关闭并带出追溯 {code}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        traces = links.traces_of_leak(entry.get("报警单号"))
        return {
            "报警单号": links.text(entry.get("报警单号")),
            "追溯编号": "、".join(row.get("追溯编号") for row in traces),
        }
