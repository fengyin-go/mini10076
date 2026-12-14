"""泄漏报警领域服务：派发抢修会真的落一张派单，并把节点与管段一起推进。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class LeakService(BaseModuleService):
    MODULE = "leak"
    ENTITY = "报警单"
    OPERATION_TERM = "派发抢修"
    LIST_FIELDS = ["报警单号", "节点编号", "报警来源", "报警时间", "接警人", "备注"]
    REQUIRED_FIELDS = ["报警单号", "节点编号", "报警来源"]
    STATUS_ORDER = ["待派单", "已派单", "已处置", "已关闭"]
    KEY_FIELD = "报警单号"
    TRANSITIONS = {
        "派发抢修": (("待派单",), "已派单"),
        "确认处置": (("已派单",), "已处置"),
        "关闭报警": (("已处置",), "已关闭"),
    }
    ABNORMAL_STATUSES = ()
    CLOSED_STATUSES = ("已关闭",)

    def before_create(self, values: dict[str, Any]) -> str | None:
        node = links.record("node", "节点编号", values.get("节点编号"))
        if node is None:
            return f"节点 {values.get('节点编号')} 还没有登记，报警无处归属"
        if node.get("status") == "已停用":
            return f"节点 {values.get('节点编号')} 已停用，不再接警"
        open_leak = links.open_leak_of_node(values.get("节点编号"))
        if open_leak is not None:
            return f"节点 {values.get('节点编号')} 已有在办报警单 {open_leak.get('报警单号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        code = entry.get("报警单号")
        if action == "派发抢修":
            team_code = links.text(values.get("队伍编号"))
            if not team_code:
                return "派发抢修必须指定队伍编号"
            team = links.record("team", "队伍编号", team_code)
            if team is None:
                return f"抢修队 {team_code} 还没有登记"
            busy = links.active_dispatch_of_team(team_code)
            if busy is not None:
                return f"抢修队 {team_code} 手上还有在办派单 {busy.get('派单号')}"
            return None
        if action == "确认处置":
            done = [
                row for row in links.dispatches_of_leak(code) if row.get("status") == "已完成"
            ]
            if not done:
                return f"报警单 {code} 下还没有已完成的派单，不能确认处置"
            return None
        if action == "关闭报警":
            escalation = links.open_escalation_of_leak(code)
            if escalation is not None:
                return f"报警单 {code} 还有在办升级单 {escalation.get('升级单号')}，不能关闭"
            for row in links.retests_of_node(entry.get("节点编号")):
                if row.get("status") in ("待复测", "不合格"):
                    return f"复测单 {row.get('复测单号')} 仍为「{row.get('status')}」，不能关闭报警"
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action != "派发抢修":
            return
        code = entry.get("报警单号")
        team_code = links.text(values.get("队伍编号"))
        order_code = links.free_code("dispatch", "派单号", "DISP", code.split("-")[-1])
        links.append_record(
            "dispatch",
            "待领取",
            派单号=order_code,
            报警单号=code,
            队伍编号=team_code,
            派单时间=links.text(entry.get("报警时间")),
            派单人=links.text(values.get("派单人")) or links.text(entry.get("接警人")),
            备注=f"由报警单 {code} 派发",
        )
        node = links.record("node", "节点编号", entry.get("节点编号"))
        if node is not None:
            if node.get("status") in ("运行中", "已隔离"):
                links.move_status("node", "节点编号", node.get("节点编号"), "抢修中")
            segment = links.record("segment", "管段编号", node.get("所属管段"))
            if segment is not None and segment.get("status") == "运行中":
                links.move_status("segment", "管段编号", segment.get("管段编号"), "已降压")
        entry["备注"] = f"已派发派单 {order_code} 给抢修队 {team_code}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        orders = links.dispatches_of_leak(entry.get("报警单号"))
        escalation = links.open_escalation_of_leak(entry.get("报警单号"))
        return {
            "派单号": "、".join(row.get("派单号") for row in orders),
            "升级单号": links.text(escalation.get("升级单号")) if escalation else "",
        }
