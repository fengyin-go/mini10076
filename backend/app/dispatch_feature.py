"""抢修派发队列：派单按派单号入队，抢修队领取隔离窗口后到场处置，回执凭令牌落库。

队列与抢修派单模块共用同一个业务键（派单号）：入队按派单号幂等，重复投递相同处置要求
返回原记录，要求不一致返回 409；已在模块里被领取的派单不允许再次入队。领取时拿到一次性
令牌与隔离序号，同一队伍同一时刻只能持有一张有效租约。回执成功后，队列把派单推进到
已完成、补一张处置记录，并在给出复测项目时补一张复测单；同一个派单号同一次领取的回执
只生效一次，回执内容被改过则按冲突拒绝。
"""

from contextlib import contextmanager
import os
from pathlib import Path
import sqlite3
import time
from uuid import uuid4

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.services import links
from app.store import ConflictError, store

router = APIRouter(prefix="/api/dispatch", tags=["抢修派发队列"])

LEASE_SECONDS = int(os.environ.get("DISPATCH_LEASE_SECONDS", "60"))


class Delivery(BaseModel):
    """一次投递：派单号是业务键，处置要求是投递内容。"""

    reference: str = Field(min_length=1, max_length=100, pattern=r"\S")
    message: str = Field(min_length=1, max_length=2000, pattern=r"\S")
    segment: str | None = Field(default=None, max_length=100)
    retest_item: str | None = Field(default=None, max_length=100)


class Lease(BaseModel):
    """领取请求：worker 是领取派单的抢修队编号。"""

    worker: str = Field(min_length=1, max_length=100, pattern=r"\S")


class Receipt(BaseModel):
    """回执请求：token 是领取时拿到的租约令牌。"""

    token: str = Field(min_length=1, max_length=100)
    action: str | None = Field(default=None, max_length=200)
    finished_at: str | None = Field(default=None, max_length=100)


class Release(BaseModel):
    """退回请求：抢修队放弃本次隔离窗口，派单回到待领取。"""

    token: str = Field(min_length=1, max_length=100)
    reason: str | None = Field(default=None, max_length=200)


@contextmanager
def database():
    path = Path(os.environ.get("DISPATCH_DB", "runtime/dispatch.sqlite3"))
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS deliveries (id INTEGER PRIMARY KEY, reference TEXT UNIQUE NOT NULL,"
                " message TEXT NOT NULL, worker TEXT, token TEXT, expires REAL, done INTEGER NOT NULL DEFAULT 0,"
                " segment TEXT, retest_item TEXT, attempts INTEGER NOT NULL DEFAULT 0,"
                " action TEXT, finished_at TEXT)"
            )
            conn.execute("BEGIN IMMEDIATE")
            yield conn
    finally:
        conn.close()


def public(row):
    state = (
        "已完成"
        if row["done"]
        else "执行中"
        if (row["expires"] or 0) > time.time()
        else "待领取"
    )
    return dict(
        id=row["id"],
        reference=row["reference"],
        message=row["message"],
        state=state,
        worker=row["worker"],
        segment=row["segment"],
        retest_item=row["retest_item"],
        attempts=row["attempts"],
        action=row["action"],
        finished_at=row["finished_at"],
    )


def _settle(row, action: str | None, finished_at: str | None) -> None:
    """回执生效后把派单推进到已完成，并补齐处置记录、复测单与管段状态。"""
    reference = row["reference"]
    if store.find_by("dispatch", "派单号", reference) is None:
        return
    payload = {
        "reference": reference,
        "attempts": row["attempts"],
        "action": action or "",
        "finished_at": finished_at or "",
    }
    try:
        with store.transact():
            if not store.receipt(f"repair-ack:{reference}:{row['attempts']}", "dispatch", payload):
                return
            order = store.find_by("dispatch", "派单号", reference)
            if order is None or order.get("status") == "已完成":
                return
            worker = row["worker"]
            if not links.handles_of_dispatch(reference):
                links.append_record(
                    "handle",
                    "已记录",
                    处置编号=links.free_code("handle", "处置编号", "HAND", reference.split("-")[-1]),
                    派单号=reference,
                    处置措施=action or "现场处置完成",
                    处置时间=finished_at or "",
                    处置人=worker or "",
                    备注=f"由抢修派发队列回执写入：{action or '现场处置完成'}",
                )
            links.move_status("dispatch", "派单号", reference, "已完成")
            order["备注"] = f"队列回执：{action or '现场处置完成'}"
            leak = links.leak_of_dispatch(reference)
            if leak is not None and leak.get("status") == "已派单":
                links.move_status("leak", "报警单号", leak.get("报警单号"), "已处置")
            if worker:
                team = store.find_by("team", "队伍编号", worker)
                if team is not None and team.get("status") in ("已出动", "抢修中"):
                    links.move_status("team", "队伍编号", worker, "已归队")
            item = row["retest_item"]
            if item and leak is not None:
                node_code = leak.get("节点编号")
                if not any(r.get("status") == "待复测" for r in links.retests_of_node(node_code)):
                    links.append_record(
                        "retest",
                        "待复测",
                        复测单号=links.free_code("retest", "复测单号", "RETE", node_code.split("-")[-1]),
                        节点编号=node_code,
                        复测项目=item,
                        复测结论="",
                        复测人="",
                        备注=f"由派单 {reference} 的队列回执带出",
                    )
            segment_code = row["segment"]
            if segment_code:
                segment = store.find_by("segment", "管段编号", segment_code)
                if segment is not None and segment.get("status") in ("运行中", "已降压"):
                    links.move_status("segment", "管段编号", segment_code, "已停气")
    except ConflictError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post("/jobs")
def enqueue(item: Delivery):
    with database() as conn:
        conn.execute(
            "INSERT INTO deliveries(reference,message,segment,retest_item) VALUES (?,?,?,?)"
            " ON CONFLICT(reference) DO NOTHING",
            (item.reference, item.message, item.segment, item.retest_item),
        )
        row = conn.execute(
            "SELECT * FROM deliveries WHERE reference=?", (item.reference,)
        ).fetchone()
        if row["message"] != item.message:
            raise HTTPException(409, "该派单号已用于另一条处置要求")
        order = store.find_by("dispatch", "派单号", item.reference)
        if order is not None and order.get("status") != "待领取":
            raise HTTPException(409, f"派单 {item.reference} 已被领取，不能再次入队")
        return public(row)


@router.get("/jobs")
def jobs():
    with database() as conn:
        return [
            public(row)
            for row in conn.execute(
                "SELECT * FROM deliveries ORDER BY id DESC LIMIT 100"
            )
        ]


@router.get("/jobs/{job_id}")
def job(job_id: int):
    with database() as conn:
        row = conn.execute("SELECT * FROM deliveries WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "派单投递不存在")
        return public(row)


@router.post("/claim")
def claim(item: Lease):
    with database() as conn:
        now = time.time()
        held = conn.execute(
            "SELECT reference FROM deliveries WHERE worker=? AND done=0 AND expires>?",
            (item.worker, now),
        ).fetchone()
        if held is not None:
            raise HTTPException(409, f"抢修队 {item.worker} 已持有派单 {held['reference']} 的隔离窗口")
        row = conn.execute(
            "SELECT id, attempts FROM deliveries WHERE done=0 AND COALESCE(expires,0)<=? ORDER BY id LIMIT 1",
            (now,),
        ).fetchone()
        if row is None:
            raise HTTPException(409, "暂时没有可领取的派单")
        token = uuid4().hex
        conn.execute(
            "UPDATE deliveries SET worker=?,token=?,expires=?,attempts=attempts+1 WHERE id=?",
            (item.worker, token, now + LEASE_SECONDS, row["id"]),
        )
        return dict(
            id=row["id"],
            token=token,
            isolation_seq=row["attempts"] + 1,
            expires=now + LEASE_SECONDS,
            worker=item.worker,
        )


@router.post("/jobs/{job_id}/heartbeat")
def heartbeat(job_id: int, receipt: Receipt):
    """续租：刷新隔离窗口，并把还没人领取的派单推进到已领取、队伍推进到已出动。"""
    with database() as conn:
        row = conn.execute("SELECT * FROM deliveries WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "派单投递不存在")
        if row["done"] or row["token"] != receipt.token or (row["expires"] or 0) <= time.time():
            raise HTTPException(409, "隔离窗口已失效，重新领取后再续租")
        expires = time.time() + LEASE_SECONDS
        conn.execute("UPDATE deliveries SET expires=? WHERE id=?", (expires, job_id))
        reference, worker = row["reference"], row["worker"]
    order = store.find_by("dispatch", "派单号", reference)
    if order is not None and order.get("status") == "待领取":
        with store.transact():
            links.move_status("dispatch", "派单号", reference, "已领取")
            order["备注"] = f"队列续租时确认领取：{worker}"
            if worker:
                team = store.find_by("team", "队伍编号", worker)
                if team is not None and team.get("status") in ("待命", "已归队"):
                    links.move_status("team", "队伍编号", worker, "已出动")
    return dict(id=job_id, expires=expires, state="执行中")


@router.post("/jobs/{job_id}/abandon")
def abandon(job_id: int, item: Release):
    """退回：放弃隔离窗口，派单回到待领取，队伍回到待命。"""
    with database() as conn:
        row = conn.execute("SELECT * FROM deliveries WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "派单投递不存在")
        if row["done"] or row["token"] != item.token:
            raise HTTPException(409, "隔离窗口已失效，无法退回")
        conn.execute(
            "UPDATE deliveries SET worker=NULL,token=NULL,expires=NULL WHERE id=?", (job_id,)
        )
        reference, worker = row["reference"], row["worker"]
    with store.transact():
        order = store.find_by("dispatch", "派单号", reference)
        if order is not None and order.get("status") == "已领取":
            links.move_status("dispatch", "派单号", reference, "待领取")
            order["备注"] = f"队列退回：{item.reason or '抢修队放弃'}"
        if worker:
            team = store.find_by("team", "队伍编号", worker)
            if team is not None and team.get("status") == "已出动":
                links.move_status("team", "队伍编号", worker, "待命")
    return dict(id=job_id, state="待领取", reason=item.reason)


@router.post("/jobs/{job_id}/ack")
def acknowledge(job_id: int, receipt: Receipt):
    with database() as conn:
        row = conn.execute("SELECT * FROM deliveries WHERE id=?", (job_id,)).fetchone()
        if row is None:
            raise HTTPException(404, "派单投递不存在")
        if row["token"] != receipt.token or (
            not row["done"] and row["expires"] <= time.time()
        ):
            raise HTTPException(409, "隔离窗口已失效，重新领取后确认")
        conn.execute(
            "UPDATE deliveries SET done=1,action=?,finished_at=? WHERE id=?",
            (receipt.action, receipt.finished_at, job_id),
        )
        settled = dict(row)
    _settle(settled, receipt.action, receipt.finished_at)
    return dict(id=job_id, state="已完成")
