"""处置追溯领域服务：追溯单必须同时对得上报警与派单，生成时把链路快照写进备注。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class TraceService(BaseModuleService):
    MODULE = "trace"
    ENTITY = "追溯记录"
    OPERATION_TERM = "生成追溯"
    LIST_FIELDS = ["追溯编号", "报警单号", "派单号", "生成时间", "备注"]
    REQUIRED_FIELDS = ["追溯编号", "报警单号", "派单号"]
    STATUS_ORDER = ["待生成", "已生成", "已作废", "已冻结"]
    KEY_FIELD = "追溯编号"
    TRANSITIONS = {
        "生成追溯": (("待生成",), "已生成"),
        "作废追溯": (("待生成", "已生成"), "已作废"),
        "冻结追溯": (("已生成",), "已冻结"),
    }
    ABNORMAL_STATUSES = ("已作废",)
    CLOSED_STATUSES = ("已冻结",)

    def before_create(self, values: dict[str, Any]) -> str | None:
        leak = links.record("leak", "报警单号", values.get("报警单号"))
        if leak is None:
            return f"报警单 {values.get('报警单号')} 还没有登记"
        order = links.record("dispatch", "派单号", values.get("派单号"))
        if order is None:
            return f"派单 {values.get('派单号')} 还没有登记"
        if links.text(order.get("报警单号")) != links.text(values.get("报警单号")):
            return f"派单 {values.get('派单号')} 属于报警单 {order.get('报警单号')}，与本单对不上"
        for row in links.traces_of_leak(values.get("报警单号")):
            if row.get("status") != "已作废":
                return f"报警单 {values.get('报警单号')} 已有追溯 {row.get('追溯编号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "生成追溯":
            order = links.record("dispatch", "派单号", entry.get("派单号"))
            if order is None or order.get("status") != "已完成":
                return f"派单 {entry.get('派单号')} 还没有完成，追溯不能生成"
            leak = links.record("leak", "报警单号", entry.get("报警单号"))
            if leak is None or leak.get("status") not in ("已处置", "已关闭"):
                return f"报警单 {entry.get('报警单号')} 还没有确认处置，追溯不能生成"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action != "生成追溯":
            return
        leak_code = entry.get("报警单号")
        orders = links.dispatches_of_leak(leak_code)
        handles = sum(len(links.handles_of_dispatch(row.get("派单号"))) for row in orders)
        leak = links.record("leak", "报警单号", leak_code)
        retests = links.retests_of_node(leak.get("节点编号")) if leak else []
        entry["备注"] = (
            f"链路快照：派单 {len(orders)} 张、处置记录 {handles} 条、复测单 {len(retests)} 张"
        )

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {
            "报警单号": links.text(entry.get("报警单号")),
            "派单号": links.text(entry.get("派单号")),
        }
