"""管网节点领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class NodeService(BaseModuleService):
    MODULE = "node"
    ENTITY = "管网节点"
    OPERATION_TERM = "隔离节点"
    ACTION_HOLD = None
    LIST_FIELDS = ["节点编号", "节点名称", "所属管段", "节点类型", "责任人", "备注"]
    REQUIRED_FIELDS = ["节点编号", "节点名称", "所属管段"]
    STATUS_ORDER = ["运行中", "已隔离", "抢修中", "已停用"]
    ACTION_RULES = {"隔离节点": "已隔离", "转入抢修": "抢修中", "停用节点": "已停用"}
    NEGATIVE_ACTIONS = ["停用节点"]
