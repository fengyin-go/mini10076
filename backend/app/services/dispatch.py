"""抢修派单领域服务：领取、到场、完成三步各自牵动队伍、管段与报警单。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class DispatchService(BaseModuleService):
    MODULE = "dispatch"
    ENTITY = "派单"
    OPERATION_TERM = "领取派单"
    LIST_FIELDS = ["派单号", "报警单号", "队伍编号", "派单时间", "派单人", "备注"]
    REQUIRED_FIELDS = ["派单号", "报警单号", "队伍编号"]
    STATUS_ORDER = ["待领取", "已领取", "已到场", "已完成"]
    KEY_FIELD = "派单号"
    TRANSITIONS = {
        "领取派单": (("待领取",), "已领取"),
        "确认到场": (("已领取",), "已到场"),
        "完成派单": (("已到场",), "已完成"),
    }
    ABNORMAL_STATUSES = ()
    CLOSED_STATUSES = ("已完成",)

    def before_create(self, values: dict[str, Any]) -> str | None:
        leak = links.record("leak", "报警单号", values.get("报警单号"))
        if leak is None:
            return f"报警单 {values.get('报警单号')} 还没有登记"
        if leak.get("status") == "已关闭":
            return f"报警单 {values.get('报警单号')} 已关闭，不能再派单"
        for row in links.dispatches_of_leak(values.get("报警单号")):
            if row.get("status") != "已完成":
                return f"报警单 {values.get('报警单号')} 已有在办派单 {row.get('派单号')}"
        if links.record("team", "队伍编号", values.get("队伍编号")) is None:
            return f"抢修队 {values.get('队伍编号')} 还没有登记"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        code = entry.get("派单号")
        if action == "领取派单":
            for row in links.rows_of("dispatch"):
                if (
                    links.text(row.get("队伍编号")) == links.text(entry.get("队伍编号"))
                    and row.get("status") != "已完成"
                    and row.get("派单号") != code
                ):
                    return f"抢修队 {entry.get('队伍编号')} 手上还有在办派单 {row.get('派单号')}"
            return None
        if action == "完成派单":
            recorded = [
                row for row in links.handles_of_dispatch(code)
                if row.get("status") in ("已记录", "已复核")
            ]
            if not recorded:
                return f"派单 {code} 下还没有已登记的处置记录，不能完成"
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        code = entry.get("派单号")
        team_code = entry.get("队伍编号")
        if action == "领取派单":
            team = links.record("team", "队伍编号", team_code)
            if team is not None and team.get("status") in ("待命", "已归队"):
                links.move_status("team", "队伍编号", team_code, "已出动")
            return
        if action == "确认到场":
            team = links.record("team", "队伍编号", team_code)
            if team is not None and team.get("status") == "已出动":
                links.move_status("team", "队伍编号", team_code, "抢修中")
            leak = links.leak_of_dispatch(code)
            if leak is not None:
                node = links.record("node", "节点编号", leak.get("节点编号"))
                if node is not None:
                    segment = links.record("segment", "管段编号", node.get("所属管段"))
                    if segment is not None and segment.get("status") in ("运行中", "已降压"):
                        links.move_status("segment", "管段编号", segment.get("管段编号"), "已停气")
                        entry["备注"] = f"到场后管段 {segment.get('管段编号')} 转入停气"
            return
        if action == "完成派单":
            leak = links.leak_of_dispatch(code)
            if leak is not None and leak.get("status") == "已派单":
                links.move_status("leak", "报警单号", leak.get("报警单号"), "已处置")
            team = links.record("team", "队伍编号", team_code)
            if team is not None and team.get("status") == "抢修中":
                links.move_status("team", "队伍编号", team_code, "已归队")

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        handles = links.handles_of_dispatch(entry.get("派单号"))
        return {
            "报警单号": links.text(entry.get("报警单号")),
            "处置编号": "、".join(row.get("处置编号") for row in handles),
        }
