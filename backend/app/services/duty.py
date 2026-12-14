"""值班安排领域服务：同一日期同一岗位只留一张生效值班，替班人不能是本人。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class DutyService(BaseModuleService):
    MODULE = "duty"
    ENTITY = "值班安排"
    OPERATION_TERM = "确认值班"
    LIST_FIELDS = ["值班编号", "值班日期", "值班人", "值班岗位", "替班人", "备注"]
    REQUIRED_FIELDS = ["值班编号", "值班日期", "值班人"]
    STATUS_ORDER = ["待确认", "已确认", "已替班", "已取消"]
    KEY_FIELD = "值班编号"
    TRANSITIONS = {
        "确认值班": (("待确认",), "已确认"),
        "登记替班": (("已确认",), "已替班"),
        "取消值班": (("待确认", "已确认"), "已取消"),
    }
    ABNORMAL_STATUSES = ("已取消",)
    CLOSED_STATUSES = ("已替班", "已取消")

    def validate(self, values: dict[str, Any]) -> list[str]:
        problems = super().validate(values)
        if links.text(values.get("值班日期")) and links.parse_time(values.get("值班日期")) is None:
            problems.append("值班日期")
        return problems

    def before_create(self, values: dict[str, Any]) -> str | None:
        day = links.text(values.get("值班日期"))
        post = links.text(values.get("值班岗位"))
        if not post:
            return "值班安排必须写明值班岗位"
        for row in links.rows_of("duty"):
            if (
                links.text(row.get("值班日期")) == day
                and links.text(row.get("值班岗位")) == post
                and row.get("status") in ("已确认", "已替班")
            ):
                return f"{day} 的 {post} 岗位已经有生效值班 {row.get('值班编号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "登记替班":
            relief = links.text(values.get("替班人")) or links.text(entry.get("替班人"))
            if not relief:
                return "登记替班必须写明替班人"
            if relief == links.text(entry.get("值班人")):
                return "替班人不能与值班人相同"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "登记替班" and links.text(values.get("替班人")):
            entry["替班人"] = links.text(values.get("替班人"))
            entry["备注"] = f"由 {entry.get('值班人')} 替班为 {entry['替班人']}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {"值班人": links.text(entry.get("值班人"))}
