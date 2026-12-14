"""处置记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class HandleService(BaseModuleService):
    MODULE = "handle"
    ENTITY = "处置记录"
    OPERATION_TERM = "登记处置"
    ACTION_HOLD = None
    LIST_FIELDS = ["处置编号", "派单号", "处置措施", "处置时间", "处置人", "备注"]
    REQUIRED_FIELDS = ["处置编号", "派单号", "处置措施"]
    STATUS_ORDER = ["待记录", "已记录", "已复核", "已作废"]
    ACTION_RULES = {"登记处置": "已记录", "提交复核": "已复核", "作废记录": "已作废"}
    NEGATIVE_ACTIONS = ["作废记录"]
