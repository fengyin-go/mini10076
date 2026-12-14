"""值班安排领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class DutyService(BaseModuleService):
    MODULE = "duty"
    ENTITY = "值班安排"
    OPERATION_TERM = "确认值班"
    ACTION_HOLD = None
    LIST_FIELDS = ["值班编号", "值班日期", "值班人", "值班岗位", "替班人", "备注"]
    REQUIRED_FIELDS = ["值班编号", "值班日期", "值班人"]
    STATUS_ORDER = ["待确认", "已确认", "已替班", "已取消"]
    ACTION_RULES = {"确认值班": "已确认", "登记替班": "已替班", "取消值班": "已取消"}
    NEGATIVE_ACTIONS = []
