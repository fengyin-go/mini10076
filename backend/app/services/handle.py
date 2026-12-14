"""处置记录领域服务：处置登记在派单到场之后，复核通过才会带出复测单。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class HandleService(BaseModuleService):
    MODULE = "handle"
    ENTITY = "处置记录"
    OPERATION_TERM = "登记处置"
    LIST_FIELDS = ["处置编号", "派单号", "处置措施", "处置时间", "处置人", "备注"]
    REQUIRED_FIELDS = ["处置编号", "派单号", "处置措施"]
    STATUS_ORDER = ["待记录", "已记录", "已复核", "已作废"]
    KEY_FIELD = "处置编号"
    TRANSITIONS = {
        "登记处置": (("待记录",), "已记录"),
        "提交复核": (("已记录",), "已复核"),
        "作废记录": (("待记录", "已记录"), "已作废"),
    }
    ABNORMAL_STATUSES = ("已作废",)
    CLOSED_STATUSES = ("已复核", "已作废")

    def before_create(self, values: dict[str, Any]) -> str | None:
        order = links.record("dispatch", "派单号", values.get("派单号"))
        if order is None:
            return f"派单 {values.get('派单号')} 还没有登记"
        if order.get("status") not in ("已到场", "已完成"):
            return f"派单 {values.get('派单号')} 当前为「{order.get('status')}」，到场之后才能登记处置"
        measure = links.text(values.get("处置措施"))
        for row in links.handles_of_dispatch(values.get("派单号")):
            if links.text(row.get("处置措施")) == measure and row.get("status") != "已作废":
                return f"派单 {values.get('派单号')} 下已经有同样的处置措施 {measure}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "登记处置" and not links.text(entry.get("处置人")):
            return f"处置记录 {entry.get('处置编号')} 没有处置人，不能登记"
        if action == "提交复核":
            reviewer = links.text(values.get("复核人"))
            if not reviewer:
                return "提交复核必须写明复核人"
            if reviewer == links.text(entry.get("处置人")):
                return "复核人不能与处置人相同"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "提交复核":
            entry["备注"] = f"复核人：{links.text(values.get('复核人'))}"

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action != "提交复核":
            return
        order_code = entry.get("派单号")
        pending = [
            row for row in links.handles_of_dispatch(order_code)
            if row.get("status") in ("待记录", "已记录")
        ]
        if pending:
            return
        leak = links.leak_of_dispatch(order_code)
        if leak is None:
            return
        node_code = leak.get("节点编号")
        if any(row.get("status") == "待复测" for row in links.retests_of_node(node_code)):
            return
        code = links.free_code("retest", "复测单号", "RETE", node_code.split("-")[-1])
        links.append_record(
            "retest",
            "待复测",
            复测单号=code,
            节点编号=node_code,
            复测项目="气密性复测",
            复测结论="",
            复测人="",
            备注=f"派单 {order_code} 的处置记录全部复核后带出",
        )
        entry["备注"] = f"复核通过，带出复测单 {code}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {"派单号": links.text(entry.get("派单号"))}
