"""用气配额领域服务：配额挂在未销户的用户上，调整必须留下调整前的气量。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class QuotaService(BaseModuleService):
    MODULE = "quota"
    ENTITY = "配额"
    OPERATION_TERM = "核定配额"
    LIST_FIELDS = ["配额编号", "用户编号", "配额气量", "生效月份", "核定人", "备注"]
    REQUIRED_FIELDS = ["配额编号", "用户编号", "配额气量"]
    STATUS_ORDER = ["待核定", "已核定", "已调整", "已作废"]
    KEY_FIELD = "配额编号"
    TRANSITIONS = {
        "核定配额": (("待核定",), "已核定"),
        "调整配额": (("已核定", "已调整"), "已调整"),
        "作废配额": (("待核定", "已核定", "已调整"), "已作废"),
    }
    ABNORMAL_STATUSES = ("已作废",)
    CLOSED_STATUSES = ("已核定", "已调整", "已作废")

    def validate(self, values: dict[str, Any]) -> list[str]:
        problems = super().validate(values)
        amount = links.text(values.get("配额气量"))
        if amount and (links.to_int(amount) or 0) <= 0:
            problems.append("配额气量")
        return problems

    def before_create(self, values: dict[str, Any]) -> str | None:
        consumer = links.record("consumer", "用户编号", values.get("用户编号"))
        if consumer is None:
            return f"用户 {values.get('用户编号')} 还没有登记"
        if consumer.get("status") == "已销户":
            return f"用户 {values.get('用户编号')} 已销户，不能再核定配额"
        month = links.text(values.get("生效月份"))
        for row in links.quotas_of_consumer(values.get("用户编号")):
            if links.text(row.get("生效月份")) == month and row.get("status") != "已作废":
                return f"用户 {values.get('用户编号')} 在 {month} 已有生效配额 {row.get('配额编号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "核定配额" and not links.text(entry.get("核定人")):
            return f"配额 {entry.get('配额编号')} 没有核定人，不能核定"
        if action == "调整配额":
            wanted = links.text(values.get("配额气量"))
            amount = links.to_int(wanted)
            if amount is None or amount <= 0:
                return "调整配额必须给出正整数的配额气量"
            if wanted == links.text(entry.get("配额气量")):
                return "调整后的配额气量与当前一致，无需调整"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "调整配额":
            before = links.text(entry.get("配额气量"))
            entry["配额气量"] = links.text(values.get("配额气量"))
            entry["备注"] = f"调整前配额气量：{before}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {"用户编号": links.text(entry.get("用户编号"))}
