"""燃气用户领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class ConsumerService(BaseModuleService):
    MODULE = "consumer"
    ENTITY = "用户"
    OPERATION_TERM = "临时停气"
    ACTION_HOLD = None
    LIST_FIELDS = ["用户编号", "用户名称", "用气地址", "用户类型", "联系人", "备注"]
    REQUIRED_FIELDS = ["用户编号", "用户名称", "用气地址"]
    STATUS_ORDER = ["正常供气", "临时停气", "已恢复", "已销户"]
    ACTION_RULES = {"临时停气": "临时停气", "恢复供气": "已恢复", "办理销户": "已销户"}
    NEGATIVE_ACTIONS = []
