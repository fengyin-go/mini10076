"""监测设备领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DeviceService(BaseModuleService):
    MODULE = "device"
    ENTITY = "监测设备"
    OPERATION_TERM = "启用设备"
    ACTION_HOLD = None
    LIST_FIELDS = ["设备编号", "设备型号", "所属节点", "校准状态", "责任人", "备注"]
    REQUIRED_FIELDS = ["设备编号", "设备型号", "所属节点"]
    STATUS_ORDER = ["待启用", "运行中", "校准中", "已停用"]
    ACTION_RULES = {"启用设备": "运行中", "转入校准": "校准中", "停用设备": "已停用"}
    NEGATIVE_ACTIONS = ["停用设备"]
