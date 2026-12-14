"""停气通知领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class NoticeService(BaseModuleService):
    MODULE = "notice"
    ENTITY = "通知"
    OPERATION_TERM = "发送通知"
    ACTION_HOLD = None
    LIST_FIELDS = ["通知编号", "管段编号", "通知范围", "通知内容", "发送人", "备注"]
    REQUIRED_FIELDS = ["通知编号", "管段编号", "通知范围"]
    STATUS_ORDER = ["待发送", "已发送", "已送达", "已撤回"]
    ACTION_RULES = {"发送通知": "已发送", "确认送达": "已送达", "撤回通知": "已撤回"}
    NEGATIVE_ACTIONS = ["撤回通知"]
