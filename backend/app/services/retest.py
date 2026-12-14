"""复测记录领域服务：不合格会带出升级单，整改之后必须再补一张复测单。"""
from __future__ import annotations

from typing import Any

from app.services import links
from app.services.base import BaseModuleService


class RetestService(BaseModuleService):
    MODULE = "retest"
    ENTITY = "复测单"
    OPERATION_TERM = "登记复测"
    LIST_FIELDS = ["复测单号", "节点编号", "复测项目", "复测结论", "复测人", "备注"]
    REQUIRED_FIELDS = ["复测单号", "节点编号", "复测项目"]
    STATUS_ORDER = ["待复测", "已复测", "不合格", "已整改"]
    KEY_FIELD = "复测单号"
    TRANSITIONS = {
        "登记复测": (("待复测",), "已复测"),
        "判定不合格": (("待复测", "已复测"), "不合格"),
        "完成整改": (("不合格",), "已整改"),
    }
    ABNORMAL_STATUSES = ("不合格",)
    CLOSED_STATUSES = ("已复测", "已整改")

    def before_create(self, values: dict[str, Any]) -> str | None:
        node = links.record("node", "节点编号", values.get("节点编号"))
        if node is None:
            return f"节点 {values.get('节点编号')} 还没有登记，复测无处归属"
        item = links.text(values.get("复测项目"))
        for row in links.retests_of_node(values.get("节点编号")):
            if links.text(row.get("复测项目")) == item and row.get("status") != "已整改":
                return f"节点 {values.get('节点编号')} 已有在办复测单 {row.get('复测单号')}"
        return None

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        if action == "登记复测" and not links.text(entry.get("复测结论")):
            return f"复测单 {entry.get('复测单号')} 没有复测结论，不能登记复测"
        if action == "判定不合格":
            leak = links.open_leak_of_node(entry.get("节点编号"))
            if leak is None:
                return f"节点 {entry.get('节点编号')} 没有在办报警单，无从升级"
            if links.open_escalation_of_leak(leak.get("报警单号")) is not None:
                return f"报警单 {leak.get('报警单号')} 已经有在办升级单"
        if action == "完成整改" and not links.text(values.get("整改说明")):
            return "完成整改必须写明整改说明"
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        if action == "登记复测":
            entry["复测人"] = links.text(values.get("复测人")) or links.text(entry.get("复测人"))
        if action == "完成整改":
            entry["备注"] = f"整改说明：{links.text(values.get('整改说明'))}"

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        node_code = entry.get("节点编号")
        if action == "判定不合格":
            leak = links.open_leak_of_node(node_code)
            code = links.free_code(
                "escalate", "升级单号", "ESCA", links.text(entry.get("复测单号")).split("-")[-1]
            )
            links.append_record(
                "escalate",
                "待处理",
                升级单号=code,
                报警单号=leak.get("报警单号") if leak else "",
                升级原因=f"复测单 {entry.get('复测单号')} 判定不合格",
                升级对象="值班经理",
                发起人=links.text(entry.get("复测人")) or "检测员",
                备注=f"由复测单 {entry.get('复测单号')} 带出",
            )
            entry["备注"] = f"不合格，带出升级单 {code}"
            return
        if action == "完成整改":
            code = links.free_code(
                "retest", "复测单号", "RETE", links.text(entry.get("复测单号")).split("-")[-1]
            )
            links.append_record(
                "retest",
                "待复测",
                复测单号=code,
                节点编号=node_code,
                复测项目=links.text(entry.get("复测项目")),
                复测结论="",
                复测人="",
                备注=f"复测单 {entry.get('复测单号')} 整改后重新复测",
            )
            entry["备注"] = f"整改完成，补复测单 {code}"

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        leak = links.open_leak_of_node(entry.get("节点编号"))
        escalation = links.open_escalation_of_leak(leak.get("报警单号")) if leak else None
        return {
            "节点编号": links.text(entry.get("节点编号")),
            "升级单号": links.text(escalation.get("升级单号")) if escalation else "",
        }
