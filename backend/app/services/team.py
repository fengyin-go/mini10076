"""抢修队领域服务：队伍同一时刻只承接一张在办派单，归队前必须先把手上的活干完。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class TeamService(BaseModuleService):
    MODULE = "team"
    ENTITY = "抢修队"
    OPERATION_TERM = "出动队伍"
    LIST_FIELDS = ["队伍编号", "队伍名称", "所属单位", "值班电话", "负责人", "备注"]
    REQUIRED_FIELDS = ["队伍编号", "队伍名称", "所属单位"]
    STATUS_ORDER = ["待命", "已出动", "抢修中", "已归队"]
    KEY_FIELD = "队伍编号"
    TRANSITIONS = {
        "出动队伍": (("待命", "已归队"), "已出动"),
        "开始抢修": (("已出动",), "抢修中"),
        "确认归队": (("已出动", "抢修中"), "已归队"),
    }
    ABNORMAL_STATUSES = ()
    CLOSED_STATUSES = ("待命", "已归队")

    def validate(self, values: dict[str, Any]) -> list[str]:
        problems = super().validate(values)
        phone = links.text(values.get("值班电话"))
        if phone and not phone.isdigit():
            problems.append("值班电话")
        return problems

    def before_create(self, values: dict[str, Any]) -> str | None:
        unit = links.text(values.get("所属单位"))
        name = links.text(values.get("队伍名称"))
        for row in links.rows_of("team"):
            if links.text(row.get("所属单位")) == unit and links.text(row.get("队伍名称")) == name:
                return f"{unit} 下已经有名为 {name} 的抢修队"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action in ("出动队伍", "确认归队"):
            busy = links.active_dispatch_of_team(entry.get("队伍编号"))
            if busy is not None:
                return f"抢修队 {entry.get('队伍编号')} 手上还有在办派单 {busy.get('派单号')}"
        return None

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        busy = links.active_dispatch_of_team(entry.get("队伍编号"))
        return {"派单号": links.text(busy.get("派单号")) if busy else ""}
