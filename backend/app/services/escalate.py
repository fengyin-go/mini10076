"""升级派发领域服务：同一报警同一时刻只允许一张在办升级单，结论给出后才能关闭。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class EscalateService(BaseModuleService):
    MODULE = "escalate"
    ENTITY = "升级单"
    OPERATION_TERM = "给出结论"
    LIST_FIELDS = ["升级单号", "报警单号", "升级原因", "升级对象", "发起人", "备注"]
    REQUIRED_FIELDS = ["升级单号", "报警单号", "升级原因"]
    STATUS_ORDER = ["待处理", "处理中", "已结论", "已关闭"]
    KEY_FIELD = "升级单号"
    TRANSITIONS = {
        "接手处理": (("待处理",), "处理中"),
        "给出结论": (("处理中",), "已结论"),
        "关闭升级": (("已结论",), "已关闭"),
    }
    ABNORMAL_STATUSES = ()
    CLOSED_STATUSES = ("已关闭",)

    def before_create(self, values: dict[str, Any]) -> str | None:
        leak = links.record("leak", "报警单号", values.get("报警单号"))
        if leak is None:
            return f"报警单 {values.get('报警单号')} 还没有登记"
        if leak.get("status") == "已关闭":
            return f"报警单 {values.get('报警单号')} 已关闭，不能再升级"
        busy = links.open_escalation_of_leak(values.get("报警单号"))
        if busy is not None:
            return f"报警单 {values.get('报警单号')} 已有在办升级单 {busy.get('升级单号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "给出结论" and not links.text(entry.get("升级对象")):
            return f"升级单 {entry.get('升级单号')} 没有升级对象，无法给出结论"
        if action == "关闭升级":
            leak = links.record("leak", "报警单号", entry.get("报警单号"))
            if leak is not None and leak.get("status") == "待派单":
                return f"报警单 {entry.get('报警单号')} 还没有派单，升级不能先关闭"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "给出结论" and links.text(values.get("结论")):
            entry["备注"] = f"结论：{links.text(values.get('结论'))}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {"报警单号": links.text(entry.get("报警单号"))}
