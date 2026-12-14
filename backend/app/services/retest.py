"""复测记录领域服务：字段、状态和动作来自业务配置，数据处理骨架由基类复用。"""
from __future__ import annotations

from app.services.base import BaseModuleService


class RetestService(BaseModuleService):
    MODULE = "retest"
    ENTITY = "复测单"
    OPERATION_TERM = "登记复测"
    ACTION_HOLD = None
    LIST_FIELDS = ["复测单号", "节点编号", "复测项目", "复测结论", "复测人", "备注"]
    REQUIRED_FIELDS = ["复测单号", "节点编号", "复测项目"]
    STATUS_ORDER = ["待复测", "已复测", "不合格", "已整改"]
    ACTION_RULES = {"登记复测": "已复测", "判定不合格": "不合格", "完成整改": "已整改"}
    NEGATIVE_ACTIONS = []
