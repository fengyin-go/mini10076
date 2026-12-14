"""燃气用户领域服务：停气与恢复跟着通知走，销户前必须先结清在办配额。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class ConsumerService(BaseModuleService):
    MODULE = "consumer"
    ENTITY = "用户"
    OPERATION_TERM = "临时停气"
    LIST_FIELDS = ["用户编号", "用户名称", "用气地址", "用户类型", "联系人", "备注"]
    REQUIRED_FIELDS = ["用户编号", "用户名称", "用气地址"]
    STATUS_ORDER = ["正常供气", "临时停气", "已恢复", "已销户"]
    KEY_FIELD = "用户编号"
    TRANSITIONS = {
        "临时停气": (("正常供气", "已恢复"), "临时停气"),
        "恢复供气": (("临时停气",), "已恢复"),
        "办理销户": (("正常供气", "已恢复"), "已销户"),
    }
    ABNORMAL_STATUSES = ("临时停气",)
    CLOSED_STATUSES = ("正常供气", "已恢复", "已销户")

    def before_create(self, values: dict[str, Any]) -> str | None:
        address = links.text(values.get("用气地址"))
        name = links.text(values.get("用户名称"))
        for row in links.rows_of("consumer"):
            if links.text(row.get("用气地址")) == address and links.text(row.get("用户名称")) == name:
                return f"用气地址 {address} 下已经有名为 {name} 的用户"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "办理销户":
            for row in links.quotas_of_consumer(entry.get("用户编号")):
                if row.get("status") in ("待核定", "已核定", "已调整"):
                    return f"用户 {entry.get('用户编号')} 还有生效中的配额 {row.get('配额编号')}，不能销户"
        return None

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        quotas = links.quotas_of_consumer(entry.get("用户编号"))
        return {"配额编号": "、".join(row.get("配额编号") for row in quotas)}
