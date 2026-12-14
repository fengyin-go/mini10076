"""抢修派单领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DispatchService(BaseModuleService):
    MODULE = "dispatch"
    ENTITY = "派单"
    OPERATION_TERM = "领取派单"
    ACTION_HOLD = None
    LIST_FIELDS = ["派单号", "报警单号", "队伍编号", "派单时间", "派单人", "备注"]
    REQUIRED_FIELDS = ["派单号", "报警单号", "队伍编号"]
    STATUS_ORDER = ["待领取", "已领取", "已到场", "已完成"]
    ACTION_RULES = {"领取派单": "已领取", "确认到场": "已到场", "完成派单": "已完成"}
    NEGATIVE_ACTIONS = []
