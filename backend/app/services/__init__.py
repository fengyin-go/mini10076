"""领域服务注册表：通用资源路由按模块 key 分派到独立业务服务。"""
from __future__ import annotations

from app.services.base import BaseModuleService
from app.services.node import NodeService
from app.services.segment import SegmentService
from app.services.pressure import PressureService
from app.services.leak import LeakService
from app.services.team import TeamService
from app.services.dispatch import DispatchService
from app.services.handle import HandleService
from app.services.retest import RetestService
from app.services.restore import RestoreService
from app.services.valve import ValveService
from app.services.consumer import ConsumerService
from app.services.notice import NoticeService
from app.services.escalate import EscalateService
from app.services.shift import ShiftService
from app.services.device import DeviceService
from app.services.report import ReportService
from app.services.audit import AuditService
from app.services.duty import DutyService
from app.services.trace import TraceService
from app.services.quota import QuotaService

SERVICES: dict[str, BaseModuleService] = {
    "node": NodeService(),
    "segment": SegmentService(),
    "pressure": PressureService(),
    "leak": LeakService(),
    "team": TeamService(),
    "dispatch": DispatchService(),
    "handle": HandleService(),
    "retest": RetestService(),
    "restore": RestoreService(),
    "valve": ValveService(),
    "consumer": ConsumerService(),
    "notice": NoticeService(),
    "escalate": EscalateService(),
    "shift": ShiftService(),
    "device": DeviceService(),
    "report": ReportService(),
    "audit": AuditService(),
    "duty": DutyService(),
    "trace": TraceService(),
    "quota": QuotaService(),
}


def service_for(module: str) -> BaseModuleService | None:
    return SERVICES.get(module)
