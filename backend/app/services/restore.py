"""恢复供气领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RestoreService(BaseModuleService):
    MODULE = "restore"
    ENTITY = "恢复单"
    OPERATION_TERM = "批准恢复"
    ACTION_HOLD = None
    LIST_FIELDS = ["恢复单号", "管段编号", "恢复时间", "批准人", "备注"]
    REQUIRED_FIELDS = ["恢复单号", "管段编号", "恢复时间"]
    STATUS_ORDER = ["待批准", "已批准", "已撤回"]
    ACTION_RULES = {"批准恢复": "已批准", "撤回恢复": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回恢复"]
