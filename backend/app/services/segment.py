"""管段台账领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class SegmentService(BaseModuleService):
    MODULE = "segment"
    ENTITY = "管段"
    OPERATION_TERM = "降压运行"
    ACTION_HOLD = None
    LIST_FIELDS = ["管段编号", "起点节点", "终点节点", "管径", "管材", "备注"]
    REQUIRED_FIELDS = ["管段编号", "起点节点", "终点节点"]
    STATUS_ORDER = ["运行中", "已降压", "已停气", "已停用"]
    ACTION_RULES = {"降压运行": "已降压", "停气隔离": "已停气", "停用管段": "已停用"}
    NEGATIVE_ACTIONS = ["停用管段"]
