"""审计记录领域服务：归档前必须能在某个模块里真的找到操作对象。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService

# 操作对象按编号回查时用到的模块与业务键。
LOCATORS = (
    ("leak", "报警单号"),
    ("dispatch", "派单号"),
    ("handle", "处置编号"),
    ("retest", "复测单号"),
    ("restore", "恢复单号"),
    ("valve", "阀门编号"),
    ("node", "节点编号"),
    ("segment", "管段编号"),
    ("notice", "通知编号"),
    ("escalate", "升级单号"),
    ("report", "报告编号"),
    ("consumer", "用户编号"),
    ("team", "队伍编号"),
    ("device", "设备编号"),
)


class AuditService(BaseModuleService):
    MODULE = "audit"
    ENTITY = "审计记录"
    OPERATION_TERM = "归档记录"
    LIST_FIELDS = ["审计编号", "操作对象", "操作类型", "操作人", "操作时间", "备注"]
    REQUIRED_FIELDS = ["审计编号", "操作对象", "操作类型"]
    STATUS_ORDER = ["待归档", "已归档", "已作废"]
    KEY_FIELD = "审计编号"
    TRANSITIONS = {
        "归档记录": (("待归档",), "已归档"),
        "作废记录": (("待归档",), "已作废"),
    }
    ABNORMAL_STATUSES = ("已作废",)
    CLOSED_STATUSES = ("已归档", "已作废")

    def locate(self, target: Any) -> tuple[str, dict[str, Any]] | None:
        """按业务编号在所有模块里回查操作对象，返回 (模块名, 记录)。"""
        for module, field in LOCATORS:
            row = links.record(module, field, target)
            if row is not None:
                return module, row
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "归档记录":
            found = self.locate(entry.get("操作对象"))
            if found is None:
                return f"操作对象 {entry.get('操作对象')} 在任何模块里都查不到，不能归档"
            if found[1].get("status") in ("已作废", "已撤回"):
                return f"操作对象 {entry.get('操作对象')} 当前为「{found[1].get('status')}」，归档没有依据"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "归档记录":
            found = self.locate(entry.get("操作对象"))
            if found is not None:
                entry["备注"] = f"归档依据：{found[0]} 模块的 {found[1].get('status')} 记录"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        found = self.locate(entry.get("操作对象"))
        return {"操作对象": links.text(entry.get("操作对象")), "挂靠模块": found[0] if found else ""}
