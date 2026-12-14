"""抢修队领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class TeamService(BaseModuleService):
    MODULE = "team"
    ENTITY = "抢修队"
    OPERATION_TERM = "出动队伍"
    ACTION_HOLD = None
    LIST_FIELDS = ["队伍编号", "队伍名称", "所属单位", "值班电话", "负责人", "备注"]
    REQUIRED_FIELDS = ["队伍编号", "队伍名称", "所属单位"]
    STATUS_ORDER = ["待命", "已出动", "抢修中", "已归队"]
    ACTION_RULES = {"出动队伍": "已出动", "开始抢修": "抢修中", "确认归队": "已归队"}
    NEGATIVE_ACTIONS = []
