"""阀门台账领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ValveService(BaseModuleService):
    MODULE = "valve"
    ENTITY = "阀门"
    OPERATION_TERM = "关闭阀门"
    ACTION_HOLD = None
    LIST_FIELDS = ["阀门编号", "所属管段", "阀门类型", "开度状态", "责任人", "备注"]
    REQUIRED_FIELDS = ["阀门编号", "所属管段", "阀门类型"]
    STATUS_ORDER = ["开启", "关闭", "检修中", "已停用"]
    ACTION_RULES = {"关闭阀门": "关闭", "转入检修": "检修中", "停用阀门": "已停用"}
    NEGATIVE_ACTIONS = ["停用阀门"]
