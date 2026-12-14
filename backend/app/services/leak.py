"""泄漏报警领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class LeakService(BaseModuleService):
    MODULE = "leak"
    ENTITY = "报警单"
    OPERATION_TERM = "派发抢修"
    ACTION_HOLD = None
    LIST_FIELDS = ["报警单号", "节点编号", "报警来源", "报警时间", "接警人", "备注"]
    REQUIRED_FIELDS = ["报警单号", "节点编号", "报警来源"]
    STATUS_ORDER = ["待派单", "已派单", "已处置", "已关闭"]
    ACTION_RULES = {"派发抢修": "已派单", "确认处置": "已处置", "关闭报警": "已关闭"}
    NEGATIVE_ACTIONS = []
