"""监测设备领域服务：设备转入校准或停用时，它采集的待确认读数一并作废。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class DeviceService(BaseModuleService):
    MODULE = "device"
    ENTITY = "监测设备"
    OPERATION_TERM = "转入校准"
    LIST_FIELDS = ["设备编号", "设备型号", "所属节点", "校准状态", "责任人", "备注"]
    REQUIRED_FIELDS = ["设备编号", "设备型号", "所属节点"]
    STATUS_ORDER = ["待启用", "运行中", "校准中", "已停用"]
    KEY_FIELD = "设备编号"
    TRANSITIONS = {
        "启用设备": (("待启用",), "运行中"),
        "转入校准": (("运行中",), "校准中"),
        "停用设备": (("待启用", "运行中", "校准中"), "已停用"),
    }
    ABNORMAL_STATUSES = ("校准中",)
    CLOSED_STATUSES = ("运行中", "已停用")

    def before_create(self, values: dict[str, Any]) -> str | None:
        node = links.record("node", "节点编号", values.get("所属节点"))
        if node is None:
            return f"节点 {values.get('所属节点')} 还没有登记，设备无处挂靠"
        model = links.text(values.get("设备型号"))
        for row in links.devices_of_node(values.get("所属节点")):
            if links.text(row.get("设备型号")) == model and row.get("status") == "运行中":
                return f"节点 {values.get('所属节点')} 下已有同型号运行中设备 {row.get('设备编号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "启用设备":
            node = links.record("node", "节点编号", entry.get("所属节点"))
            if node is None or node.get("status") == "已停用":
                return f"节点 {entry.get('所属节点')} 已停用，设备不能启用"
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action not in ("转入校准", "停用设备"):
            return
        reason = "设备转入校准" if action == "转入校准" else "设备已停用"
        dropped = []
        for reading in links.readings_of_device(entry.get("设备编号")):
            if reading.get("status") == "待确认":
                links.move_status("pressure", "读数编号", reading.get("读数编号"), "已丢弃")
                links.patch_record(reading, 备注=reason)
                dropped.append(reading.get("读数编号"))
        if dropped:
            entry["备注"] = f"{reason}，作废待确认读数：{'、'.join(dropped)}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        readings = links.readings_of_device(entry.get("设备编号"))
        return {
            "节点编号": links.text(entry.get("所属节点")),
            "读数编号": "、".join(row.get("读数编号") for row in readings),
        }
