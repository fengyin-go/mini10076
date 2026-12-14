"""停气通知领域服务：通知范围里的用户编号必须真实存在，发送即停气，送达留凭据。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class NoticeService(BaseModuleService):
    MODULE = "notice"
    ENTITY = "通知"
    OPERATION_TERM = "发送通知"
    LIST_FIELDS = ["通知编号", "管段编号", "通知范围", "通知内容", "发送人", "备注"]
    REQUIRED_FIELDS = ["通知编号", "管段编号", "通知范围"]
    STATUS_ORDER = ["待发送", "已发送", "已送达", "已撤回"]
    KEY_FIELD = "通知编号"
    TRANSITIONS = {
        "发送通知": (("待发送",), "已发送"),
        "确认送达": (("已发送",), "已送达"),
        "撤回通知": (("待发送", "已发送"), "已撤回"),
    }
    ABNORMAL_STATUSES = ("已撤回",)
    CLOSED_STATUSES = ("已送达", "已撤回")

    def before_create(self, values: dict[str, Any]) -> str | None:
        segment = links.record("segment", "管段编号", values.get("管段编号"))
        if segment is None:
            return f"管段 {values.get('管段编号')} 还没有登记"
        codes = links.scope_codes(values.get("通知范围"))
        if not codes:
            return "通知范围里至少要有一个用户编号"
        missing = [code for code in codes if links.record("consumer", "用户编号", code) is None]
        if missing:
            return f"通知范围里的用户编号不存在：{'、'.join(missing)}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        segment = links.record("segment", "管段编号", entry.get("管段编号"))
        if action == "发送通知":
            if not links.text(entry.get("发送人")):
                return f"通知 {entry.get('通知编号')} 没有发送人，不能发送"
            if segment is None or segment.get("status") not in ("已降压", "已停气"):
                return f"管段 {entry.get('管段编号')} 还在正常供气，不需要发停气通知"
            return None
        if action == "确认送达":
            for consumer in links.consumers_in_scope(entry.get("通知范围")):
                if consumer.get("status") != "临时停气":
                    return f"通知范围内的用户 {consumer.get('用户编号')} 当前为「{consumer.get('status')}」，送达对不上"
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        consumers = links.consumers_in_scope(entry.get("通知范围"))
        if action == "发送通知":
            stopped = []
            for consumer in consumers:
                if consumer.get("status") in ("正常供气", "已恢复"):
                    links.move_status("consumer", "用户编号", consumer.get("用户编号"), "临时停气")
                    stopped.append(consumer.get("用户编号"))
            entry["备注"] = f"发送后临时停气：{'、'.join(stopped)}" if stopped else "发送后范围内用户已停气"
            return
        if action == "确认送达":
            for consumer in consumers:
                links.patch_record(consumer, 备注=f"已告知：通知 {entry.get('通知编号')}")
            links.mark("consumer")
            entry["备注"] = f"送达凭据已留存，覆盖用户 {len(consumers)} 户"
            return
        if action == "撤回通知":
            back = []
            for consumer in consumers:
                if consumer.get("status") == "临时停气":
                    links.move_status("consumer", "用户编号", consumer.get("用户编号"), "已恢复")
                    back.append(consumer.get("用户编号"))
            entry["备注"] = f"撤回后恢复供气：{'、'.join(back)}" if back else "撤回时范围内无停气用户"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        return {
            "管段编号": links.text(entry.get("管段编号")),
            "用户编号": "、".join(links.scope_codes(entry.get("通知范围"))),
        }
