"""跨模块业务链路测试：每条用例都从真实示例数据出发，断言落库后的业务结果。"""

import json
import os
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app.dispatch_feature import (
    Delivery,
    Lease,
    Receipt,
    Release,
    abandon,
    acknowledge,
    claim,
    enqueue,
    heartbeat,
    jobs,
)
from app.seed import SEED_ROWS
from app.services import SERVICES, links
from app.store import store


class BusinessCase(unittest.TestCase):
    """把模块库指向临时文件并重置成示例数据，保证每条用例互相独立。"""

    FIELD = {
        "node": "节点编号", "segment": "管段编号", "pressure": "读数编号",
        "leak": "报警单号", "team": "队伍编号", "dispatch": "派单号",
        "handle": "处置编号", "retest": "复测单号", "restore": "恢复单号",
        "valve": "阀门编号", "consumer": "用户编号", "notice": "通知编号",
        "escalate": "升级单号", "shift": "交接单号", "device": "设备编号",
        "report": "报告编号", "audit": "审计编号", "duty": "值班编号",
        "trace": "追溯编号", "quota": "配额编号",
    }

    def setUp(self):
        temp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(
            patch.dict(os.environ, {"DISPATCH_DB": str(Path(temp) / "dispatch.db")})
        )
        store.path = Path(temp) / "workbench.sqlite3"
        with closing(store.connect()) as db, db:
            db.execute("DROP TABLE IF EXISTS modules")
            db.execute("DROP TABLE IF EXISTS receipts")
            db.execute("CREATE TABLE modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)")
            db.execute(
                "CREATE TABLE receipts (receipt_key TEXT PRIMARY KEY, module TEXT NOT NULL,"
                " digest TEXT NOT NULL, applied REAL NOT NULL)"
            )
            db.executemany(
                "INSERT INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def entry(self, module, code):
        found = store.find_by(module, self.FIELD[module], code)
        self.assertIsNotNone(found, f"{module} 里找不到 {code}")
        return found

    def act(self, module, code, action, **values):
        return SERVICES[module].run_action(self.entry(module, code)["id"], action, values)

    def create(self, module, **values):
        return SERVICES[module].create_entry(values)


class PressureToLeakTests(BusinessCase):
    def test_overlimit_reading_opens_a_leak(self):
        made = self.create(
            "pressure", 读数编号="PRES-0100", 节点编号="NODE-0004",
            压力值="70", 采集时间="2026-09-06 08:00", 采集设备="", 备注="末端骤降",
        )
        self.assertTrue(made.ok, made.message)
        moved = self.act("pressure", "PRES-0100", "标记超限")
        self.assertTrue(moved.ok, moved.message)
        leak = links.open_leak_of_node("NODE-0004")
        self.assertIsNotNone(leak)
        self.assertEqual(leak.get("报警来源"), "压力超限")
        self.assertIn(leak.get("报警单号"), moved.entry["备注"])
        self.assertEqual(self.entry("pressure", "PRES-0100")["status"], "超限")

    def test_untrusted_device_reading_is_rejected(self):
        made = self.create(
            "pressure", 读数编号="PRES-0101", 节点编号="NODE-0003",
            压力值="110", 采集时间="2026-09-06 09:00", 采集设备="DEVI-0003", 备注="",
        )
        self.assertFalse(made.ok)
        self.assertIn("DEVI-0003", made.message)

    def test_same_reading_code_is_replayed(self):
        first = self.create(
            "pressure", 读数编号="PRES-0001", 节点编号="NODE-0001",
            压力值="330", 采集时间="2026-09-06 10:00", 采集设备="", 备注="",
        )
        second = self.create(
            "pressure", 读数编号="PRES-0001", 节点编号="NODE-0001",
            压力值="999", 采集时间="2026-09-06 11:00", 采集设备="", 备注="",
        )
        self.assertTrue(second.replayed)
        self.assertEqual(second.entry["压力值"], first.entry["压力值"])


class DispatchChainTests(BusinessCase):
    def test_dispatch_creates_order_and_moves_node_and_segment(self):
        result = self.act("leak", "LEAK-0001", "派发抢修", 队伍编号="TEAM-0001")
        self.assertTrue(result.ok, result.message)
        orders = links.dispatches_of_leak("LEAK-0001")
        self.assertEqual(len(orders), 1)
        self.assertEqual(orders[0].get("队伍编号"), "TEAM-0001")
        self.assertEqual(self.entry("leak", "LEAK-0001")["status"], "已派单")
        self.assertEqual(self.entry("node", "NODE-0001")["status"], "抢修中")
        self.assertEqual(self.entry("segment", "SEGM-0001")["status"], "已降压")

    def test_dispatch_without_team_is_rejected(self):
        result = self.act("leak", "LEAK-0001", "派发抢修")
        self.assertFalse(result.ok)
        self.assertIn("队伍编号", result.message)

    def test_busy_team_cannot_take_another_order(self):
        result = self.act("leak", "LEAK-0001", "派发抢修", 队伍编号="TEAM-0003")
        self.assertFalse(result.ok)
        self.assertIn("DISP-0001", result.message)

    def test_claim_arrive_and_complete_move_team_and_segment(self):
        self.act("leak", "LEAK-0001", "派发抢修", 队伍编号="TEAM-0001")
        code = links.dispatches_of_leak("LEAK-0001")[0]["派单号"]
        self.assertTrue(self.act("dispatch", code, "领取派单").ok)
        self.assertEqual(self.entry("team", "TEAM-0001")["status"], "已出动")
        self.assertTrue(self.act("dispatch", code, "确认到场").ok)
        self.assertEqual(self.entry("team", "TEAM-0001")["status"], "抢修中")
        self.assertEqual(self.entry("segment", "SEGM-0001")["status"], "已停气")
        blocked = self.act("dispatch", code, "完成派单")
        self.assertFalse(blocked.ok)
        self.assertIn("处置记录", blocked.message)

    def test_handle_review_opens_a_retest(self):
        self.act("leak", "LEAK-0001", "派发抢修", 队伍编号="TEAM-0001")
        code = links.dispatches_of_leak("LEAK-0001")[0]["派单号"]
        self.act("dispatch", code, "领取派单")
        self.act("dispatch", code, "确认到场")
        made = self.create(
            "handle", 处置编号="HAND-0100", 派单号=code,
            处置措施="更换阀门密封圈", 处置时间="2026-09-06 14:00", 处置人="周涛", 备注="",
        )
        self.assertTrue(made.ok, made.message)
        self.assertTrue(self.act("handle", "HAND-0100", "登记处置").ok)
        self.assertFalse(self.act("handle", "HAND-0100", "提交复核", 复核人="周涛").ok)
        reviewed = self.act("handle", "HAND-0100", "提交复核", 复核人="张伟")
        self.assertTrue(reviewed.ok, reviewed.message)
        retests = links.retests_of_node("NODE-0001")
        self.assertEqual(len(retests), 1)
        self.assertEqual(retests[0].get("status"), "待复测")
        self.assertTrue(self.act("dispatch", code, "完成派单").ok)
        self.assertEqual(self.entry("leak", "LEAK-0001")["status"], "已处置")
        self.assertEqual(self.entry("team", "TEAM-0001")["status"], "已归队")

    def test_handle_before_arrival_is_rejected(self):
        made = self.create(
            "handle", 处置编号="HAND-0101", 派单号="DISP-0001",
            处置措施="带压封堵", 处置时间="2026-09-06 15:00", 处置人="周涛", 备注="",
        )
        self.assertFalse(made.ok)
        self.assertIn("到场", made.message)


class RetestAndRestoreTests(BusinessCase):
    def _clear_escalation(self):
        self.act("escalate", "ESCA-0001", "接手处理")
        self.act("escalate", "ESCA-0001", "给出结论")
        self.assertTrue(self.act("escalate", "ESCA-0001", "关闭升级").ok)

    def test_failed_retest_opens_an_escalation(self):
        self._clear_escalation()
        self.act("retest", "RETE-0002", "判定不合格")
        escalations = links.escalations_of_leak("LEAK-0002")
        codes = [row.get("升级单号") for row in escalations]
        self.assertEqual(len(codes), 2)
        self.assertEqual(self.entry("retest", "RETE-0002")["status"], "不合格")

    def test_rectification_opens_a_second_retest(self):
        self._clear_escalation()
        self.act("retest", "RETE-0002", "判定不合格")
        self.assertFalse(self.act("retest", "RETE-0002", "完成整改").ok)
        self.assertTrue(self.act("retest", "RETE-0002", "完成整改", 整改说明="重新焊接").ok)
        pending = [row for row in links.retests_of_node("NODE-0003") if row["status"] == "待复测"]
        self.assertEqual(len(pending), 1)

    def test_restore_is_blocked_by_open_work(self):
        made = self.create(
            "restore", 恢复单号="REST-0100", 管段编号="SEGM-0002",
            恢复时间="2026-09-07 09:00", 批准人="刘洋", 备注="",
        )
        self.assertTrue(made.ok, made.message)
        blocked = self.act("restore", "REST-0100", "批准恢复")
        self.assertFalse(blocked.ok)
        self.assertIn("LEAK-0002", blocked.message)
        self.assertEqual(self.entry("segment", "SEGM-0002")["status"], "已降压")

    def test_restore_releases_segment_nodes_and_consumers(self):
        self.act("notice", "NOTI-0002", "发送通知")
        self.assertEqual(self.entry("consumer", "CONS-0003")["status"], "临时停气")
        self.assertTrue(self.act("notice", "NOTI-0002", "确认送达").ok)
        approved = self.act("restore", "REST-0001", "批准恢复")
        self.assertTrue(approved.ok, approved.message)
        self.assertEqual(self.entry("segment", "SEGM-0003")["status"], "运行中")
        self.assertEqual(self.entry("consumer", "CONS-0003")["status"], "已恢复")
        self.assertIn("CONS-0003", approved.entry["备注"])

    def test_withdrawn_restore_puts_segment_back(self):
        self.act("restore", "REST-0001", "批准恢复")
        self.act("restore", "REST-0001", "撤回恢复")
        self.assertEqual(self.entry("segment", "SEGM-0003")["status"], "已停气")


class ValveAndNoticeTests(BusinessCase):
    def test_closing_valve_lowers_segment(self):
        self.assertTrue(self.act("valve", "VALV-0001", "关闭阀门").ok)
        self.assertEqual(self.entry("segment", "SEGM-0001")["status"], "已降压")

    def test_valve_maintenance_is_blocked_during_repair(self):
        blocked = self.act("valve", "VALV-0002", "转入检修")
        self.assertFalse(blocked.ok)
        self.assertIn("LEAK-0002", blocked.message)

    def test_notice_scope_must_exist(self):
        made = self.create(
            "notice", 通知编号="NOTI-0100", 管段编号="SEGM-0003",
            通知范围="CONS-9999", 通知内容="停气通知", 发送人="何芳", 备注="",
        )
        self.assertFalse(made.ok)
        self.assertIn("CONS-9999", made.message)

    def test_notice_on_running_segment_is_rejected(self):
        made = self.create(
            "notice", 通知编号="NOTI-0101", 管段编号="SEGM-0001",
            通知范围="CONS-0001", 通知内容="停气通知", 发送人="何芳", 备注="",
        )
        self.assertTrue(made.ok, made.message)
        blocked = self.act("notice", "NOTI-0101", "发送通知")
        self.assertFalse(blocked.ok)
        self.assertIn("正常供气", blocked.message)


class DeviceAndReportTests(BusinessCase):
    def test_calibration_drops_pending_readings(self):
        self.create(
            "pressure", 读数编号="PRES-0200", 节点编号="NODE-0001",
            压力值="300", 采集时间="2026-09-07 08:00", 采集设备="DEVI-0001", 备注="",
        )
        moved = self.act("device", "DEVI-0001", "转入校准")
        self.assertTrue(moved.ok, moved.message)
        self.assertEqual(self.entry("pressure", "PRES-0200")["status"], "已丢弃")
        self.assertEqual(self.entry("pressure", "PRES-0001")["status"], "已丢弃")
        self.assertIn("PRES-0200", moved.entry["备注"])

    def test_report_audit_closes_leak_and_opens_trace(self):
        self.assertTrue(self.act("escalate", "ESCA-0002", "关闭升级").ok)
        self.assertTrue(self.act("trace", "TRAC-0001", "作废追溯").ok)
        self.assertTrue(self.act("report", "REPO-0001", "提交报告").ok)
        blocked = self.act("report", "REPO-0001", "审核通过", 审核人="周涛")
        self.assertFalse(blocked.ok)
        approved = self.act("report", "REPO-0001", "审核通过", 审核人="刘洋")
        self.assertTrue(approved.ok, approved.message)
        self.assertEqual(self.entry("leak", "LEAK-0003")["status"], "已关闭")
        live = [row for row in links.traces_of_leak("LEAK-0003") if row["status"] != "已作废"]
        self.assertEqual(len(live), 1)
        self.assertEqual(live[0].get("派单号"), "DISP-0002")

    def test_trace_snapshot_counts_the_chain(self):
        generated = self.act("trace", "TRAC-0001", "生成追溯")
        self.assertTrue(generated.ok, generated.message)
        self.assertIn("派单 1 张", generated.entry["备注"])
        self.assertIn("处置记录 1 条", generated.entry["备注"])

    def test_trace_with_mismatched_order_is_rejected(self):
        made = self.create(
            "trace", 追溯编号="TRAC-0100", 报警单号="LEAK-0001",
            派单号="DISP-0002", 生成时间="", 备注="",
        )
        self.assertFalse(made.ok)
        self.assertIn("LEAK-0003", made.message)


class ShiftDutyQuotaAuditTests(BusinessCase):
    def test_handover_records_open_leaks_and_blocks_confirmation(self):
        self.assertTrue(self.act("shift", "SHIF-0001", "提交交接").ok)
        self.assertIn("LEAK-0001", self.entry("shift", "SHIF-0001")["遗留事项"])
        blocked = self.act("shift", "SHIF-0001", "确认接班")
        self.assertFalse(blocked.ok)
        self.assertIn("LEAK-0001", blocked.message)

    def test_relief_cannot_be_the_same_person(self):
        self.assertTrue(self.act("duty", "DUTY-0001", "确认值班").ok)
        blocked = self.act("duty", "DUTY-0001", "登记替班", 替班人="张伟")
        self.assertFalse(blocked.ok)
        self.assertTrue(self.act("duty", "DUTY-0001", "登记替班", 替班人="赵敏").ok)
        self.assertEqual(self.entry("duty", "DUTY-0001")["status"], "已替班")

    def test_quota_adjustment_keeps_the_previous_amount(self):
        self.assertTrue(self.act("quota", "QUOT-0002", "调整配额", 配额气量="800").ok is False)
        adjusted = self.act("quota", "QUOT-0002", "调整配额", 配额气量="950")
        self.assertTrue(adjusted.ok, adjusted.message)
        self.assertEqual(adjusted.entry["配额气量"], "950")
        self.assertIn("800", adjusted.entry["备注"])

    def test_closing_account_is_blocked_by_live_quota(self):
        blocked = self.act("consumer", "CONS-0001", "办理销户")
        self.assertFalse(blocked.ok)
        self.assertIn("QUOT-0001", blocked.message)

    def test_audit_archive_requires_a_real_target(self):
        made = self.create(
            "audit", 审计编号="AUDI-0100", 操作对象="DISP-9999",
            操作类型="完成派单", 操作人="孙磊", 操作时间="2026-09-07 10:00", 备注="",
        )
        self.assertTrue(made.ok, made.message)
        blocked = self.act("audit", "AUDI-0100", "归档记录")
        self.assertFalse(blocked.ok)
        self.assertTrue(self.act("audit", "AUDI-0001", "归档记录").ok)
        self.assertIn("dispatch", self.entry("audit", "AUDI-0001")["备注"])


class RepairQueueTests(BusinessCase):
    def _order(self):
        self.act("leak", "LEAK-0001", "派发抢修", 队伍编号="TEAM-0001")
        return links.dispatches_of_leak("LEAK-0001")[0]["派单号"]

    def test_enqueue_rejects_a_claimed_order(self):
        from fastapi import HTTPException

        with self.assertRaises(HTTPException) as error:
            enqueue(Delivery(reference="DISP-0001", message="支线抢修"))
        self.assertEqual(error.exception.status_code, 409)

    def test_receipt_settles_the_order_exactly_once(self):
        code = self._order()
        enqueue(Delivery(reference=code, message="带压封堵", retest_item="气密性复测"))
        lease = claim(Lease(worker="TEAM-0001"))
        heartbeat(lease["id"], Receipt(token=lease["token"]))
        acknowledge(lease["id"], Receipt(token=lease["token"], action="带压封堵", finished_at="2026-09-07 11:00"))
        self.assertEqual(self.entry("dispatch", code)["status"], "已完成")
        self.assertEqual(self.entry("leak", "LEAK-0001")["status"], "已处置")
        self.assertEqual(self.entry("team", "TEAM-0001")["status"], "已归队")
        handles = links.handles_of_dispatch(code)
        self.assertEqual(len(handles), 1)
        self.assertEqual(handles[0].get("处置措施"), "带压封堵")
        retests = links.retests_of_node("NODE-0001")
        self.assertEqual(len(retests), 1)
        acknowledge(lease["id"], Receipt(token=lease["token"], action="带压封堵", finished_at="2026-09-07 11:00"))
        self.assertEqual(len(links.handles_of_dispatch(code)), 1)
        self.assertEqual(len(links.retests_of_node("NODE-0001")), 1)

    def test_changed_receipt_content_is_a_conflict(self):
        from fastapi import HTTPException

        code = self._order()
        enqueue(Delivery(reference=code, message="带压封堵"))
        lease = claim(Lease(worker="TEAM-0001"))
        acknowledge(lease["id"], Receipt(token=lease["token"], action="带压封堵", finished_at="2026-09-07 11:00"))
        with self.assertRaises(HTTPException) as error:
            acknowledge(lease["id"], Receipt(token=lease["token"], action="更换管段", finished_at="2026-09-07 12:00"))
        self.assertEqual(error.exception.status_code, 409)

    def test_one_team_holds_one_window(self):
        from fastapi import HTTPException

        code = self._order()
        enqueue(Delivery(reference=code, message="带压封堵"))
        claim(Lease(worker="TEAM-0001"))
        with self.assertRaises(HTTPException) as error:
            claim(Lease(worker="TEAM-0001"))
        self.assertEqual(error.exception.status_code, 409)

    def test_heartbeat_claims_the_order_and_abandon_returns_it(self):
        code = self._order()
        enqueue(Delivery(reference=code, message="带压封堵"))
        lease = claim(Lease(worker="TEAM-0001"))
        heartbeat(lease["id"], Receipt(token=lease["token"]))
        self.assertEqual(self.entry("dispatch", code)["status"], "已领取")
        abandon(lease["id"], Release(token=lease["token"], reason="车辆故障"))
        self.assertEqual(self.entry("dispatch", code)["status"], "待领取")
        self.assertEqual(self.entry("team", "TEAM-0001")["status"], "待命")
        self.assertEqual(jobs()[0]["state"], "待领取")


if __name__ == "__main__":
    unittest.main()
