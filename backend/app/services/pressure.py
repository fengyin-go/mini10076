"""压力监测领域服务：读数只在设备可采信时入账，超限读数会带出泄漏排查。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class PressureService(BaseModuleService):
    MODULE = "pressure"
    ENTITY = "压力读数"
    OPERATION_TERM = "标记超限"
    LIST_FIELDS = ["读数编号", "节点编号", "压力值", "采集时间", "采集设备", "备注"]
    REQUIRED_FIELDS = ["读数编号", "节点编号", "压力值"]
    STATUS_ORDER = ["待确认", "已确认", "超限", "已丢弃"]
    KEY_FIELD = "读数编号"
    TRANSITIONS = {
        "确认读数": (("待确认",), "已确认"),
        "标记超限": (("待确认", "已确认"), "超限"),
        "丢弃读数": (("待确认",), "已丢弃"),
    }
    ABNORMAL_STATUSES = ("超限",)
    CLOSED_STATUSES = ("已确认", "已丢弃")

    def validate(self, values: dict[str, Any]) -> list[str]:
        problems = super().validate(values)
        if links.text(values.get("压力值")) and links.to_int(values.get("压力值")) is None:
            problems.append("压力值")
        return problems

    def before_create(self, values: dict[str, Any]) -> str | None:
        node = links.record("node", "节点编号", values.get("节点编号"))
        if node is None:
            return f"节点 {values.get('节点编号')} 还没有登记，读数无处归属"
        if node.get("status") == "已停用":
            return f"节点 {values.get('节点编号')} 已停用，不再接收读数"
        device = links.text(values.get("采集设备"))
        if device and links.trusted_device(device) is None:
            return f"采集设备 {device} 不在运行中，这条读数不采信"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "标记超限":
            node = links.record("node", "节点编号", entry.get("节点编号"))
            if node is None or node.get("status") == "已停用":
                return f"节点 {entry.get('节点编号')} 已停用，不能再标记超限"
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action != "标记超限":
            return
        node_code = entry.get("节点编号")
        leak = links.open_leak_of_node(node_code)
        if leak is not None:
            entry["备注"] = f"超限读数并入在办报警单 {leak.get('报警单号')}"
            return
        code = links.free_code("leak", "报警单号", "LEAK", links.text(entry.get("读数编号")))
        links.append_record(
            "leak",
            "待派单",
            报警单号=code,
            节点编号=node_code,
            报警来源="压力超限",
            报警时间=links.text(entry.get("采集时间")),
            接警人="压力监测自动接警",
            备注=f"由读数 {entry.get('读数编号')} 超限触发排查",
        )
        entry["备注"] = f"超限读数带出报警单 {code}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        leak = links.open_leak_of_node(entry.get("节点编号"))
        return {
            "节点编号": links.text(entry.get("节点编号")),
            "报警单号": links.text(leak.get("报警单号")) if leak else "",
        }
