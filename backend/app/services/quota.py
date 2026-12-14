"""用气配额领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class QuotaService(BaseModuleService):
    MODULE = "quota"
    ENTITY = "配额"
    OPERATION_TERM = "核定配额"
    ACTION_HOLD = None
    LIST_FIELDS = ["配额编号", "用户编号", "配额气量", "生效月份", "核定人", "备注"]
    REQUIRED_FIELDS = ["配额编号", "用户编号", "配额气量"]
    STATUS_ORDER = ["待核定", "已核定", "已调整", "已作废"]
    ACTION_RULES = {"核定配额": "已核定", "调整配额": "已调整", "作废配额": "已作废"}
    NEGATIVE_ACTIONS = ["作废配额"]
