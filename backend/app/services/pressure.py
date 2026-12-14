"""压力监测领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class PressureService(BaseModuleService):
    MODULE = "pressure"
    ENTITY = "压力读数"
    OPERATION_TERM = "确认读数"
    ACTION_HOLD = None
    LIST_FIELDS = ["读数编号", "节点编号", "压力值", "采集时间", "采集设备", "备注"]
    REQUIRED_FIELDS = ["读数编号", "节点编号", "压力值"]
    STATUS_ORDER = ["待确认", "已确认", "超限", "已丢弃"]
    ACTION_RULES = {"确认读数": "已确认", "标记超限": "超限", "丢弃读数": "已丢弃"}
    NEGATIVE_ACTIONS = []
