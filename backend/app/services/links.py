"""跨模块数据流：把各模块记录按业务单号串起来，供领域服务读取与写入。

这里的函数都在当前事务里直接读写 `store`，因此可以被任意模块服务调用而不产生嵌套
事务。凡是需要「另一个模块真的多出一份东西」的动作，都通过 `append_record` /
`move_status` 写入目标模块，而不是只在备注里提一句。
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from app.store import store

SCOPE_SEPARATORS = ("、", "，", ",", ";", "；", " ")


def text(value: Any) -> str:
    return str(value or "").strip()


def to_int(value: Any) -> int | None:
    """把「3」「3 立方米」「1200m3」这类录入解析成整数；解析不了返回 None。"""
    raw = text(value)
    for unit in ("立方米", "方", "m3", "M3", "吨", "台", "个", "处"):
        raw = raw.replace(unit, "")
    raw = raw.strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def parse_time(value: Any) -> datetime | None:
    raw = text(value).replace("/", "-")
    for pattern in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, pattern)
        except ValueError:
            continue
    return None


def rows_of(module: str) -> list[dict[str, Any]]:
    return store.rows(module)


def record(module: str, field: str, value: Any) -> dict[str, Any] | None:
    return store.find_by(module, field, value)


def records_of(module: str, field: str, value: Any) -> list[dict[str, Any]]:
    return store.find_all(module, field, value)


def free_code(module: str, field: str, prefix: str, suffix: str) -> str:
    """按前缀与业务后缀取一个尚未占用的单号；同一后缀再次使用时自动加序号。

    驳回后重新提交、同一报警第二次派发这类场景会再次走到同一个后缀，直接复用旧单号
    会让新记录写不进去，所以这里保证单号唯一。
    """
    base = f"{prefix}-{suffix}"
    if record(module, field, base) is None:
        return base
    index = 2
    while record(module, field, f"{base}-{index}") is not None:
        index += 1
    return f"{base}-{index}"


def append_record(module: str, status: str, **fields: Any) -> dict[str, Any]:
    """在当前事务里向另一个模块追加一条记录，标记按目标模块自己的口径计算。"""
    from app.services import service_for

    entry: dict[str, Any] = {"id": store.next_id(module), "status": status}
    entry.update({name: ("" if value is None else value) for name, value in fields.items()})
    service = service_for(module)
    if service is not None:
        service.refresh_flags(entry)
    else:
        entry["pending"] = True
        entry["abnormal"] = False
    store.rows(module).append(entry)
    store.touch(module)
    return entry


def mark(module: str) -> None:
    """声明某个模块在当前事务里被就地改过，提交时写回。"""
    store.touch(module)


def patch_record(entry: dict[str, Any], **updates: Any) -> dict[str, Any]:
    entry.update(updates)
    return entry


def move_status(module: str, field: str, value: Any, status: str) -> dict[str, Any] | None:
    """把另一个模块里的既有记录推进到指定状态，并按目标模块口径重算标记。"""
    from app.services import service_for

    entry = record(module, field, value)
    if entry is None:
        return None
    entry["status"] = status
    service = service_for(module)
    if service is not None:
        service.refresh_flags(entry)
    store.touch(module)
    return entry


# ---------- 管网结构 ----------

def nodes_of_segment(segment_code: str) -> list[dict[str, Any]]:
    return records_of("node", "所属管段", segment_code)


def segment_of_node(node_code: str) -> dict[str, Any] | None:
    node = record("node", "节点编号", node_code)
    if node is None:
        return None
    return record("segment", "管段编号", node.get("所属管段"))


def valves_of_segment(segment_code: str) -> list[dict[str, Any]]:
    return records_of("valve", "所属管段", segment_code)


# ---------- 报警与派单 ----------

def leaks_of_node(node_code: str) -> list[dict[str, Any]]:
    return records_of("leak", "节点编号", node_code)


def open_leak_of_node(node_code: str) -> dict[str, Any] | None:
    """该节点当前没有关闭的报警单；同一节点同一时刻只允许一张在办报警单。"""
    for row in leaks_of_node(node_code):
        if row.get("status") != "已关闭":
            return row
    return None


def dispatches_of_leak(leak_code: str) -> list[dict[str, Any]]:
    return records_of("dispatch", "报警单号", leak_code)


def active_dispatch_of_team(team_code: str) -> dict[str, Any] | None:
    """该队伍手上还没完成的派单；同一队伍同一时刻只允许一张在办派单。"""
    for row in rows_of("dispatch"):
        if text(row.get("队伍编号")) == text(team_code) and row.get("status") != "已完成":
            return row
    return None


def handles_of_dispatch(dispatch_code: str) -> list[dict[str, Any]]:
    return records_of("handle", "派单号", dispatch_code)


def leak_of_dispatch(dispatch_code: str) -> dict[str, Any] | None:
    order = record("dispatch", "派单号", dispatch_code)
    if order is None:
        return None
    return record("leak", "报警单号", order.get("报警单号"))


# ---------- 复测与恢复 ----------

def retests_of_node(node_code: str) -> list[dict[str, Any]]:
    return records_of("retest", "节点编号", node_code)


def restores_of_segment(segment_code: str) -> list[dict[str, Any]]:
    return records_of("restore", "管段编号", segment_code)


def restore_blockers(segment_code: str) -> list[str]:
    """列出这段管段现在还不能恢复供气的具体原因。"""
    reasons: list[str] = []
    for node in nodes_of_segment(segment_code):
        code = node.get("节点编号")
        leak = open_leak_of_node(code)
        if leak is not None and leak.get("status") != "已处置":
            reasons.append(f"报警单 {leak.get('报警单号')} 仍为「{leak.get('status')}」，尚未确认处置")
        retests = retests_of_node(code)
        if not retests:
            reasons.append(f"节点 {code} 还没有任何复测单")
        for row in retests:
            if row.get("status") == "待复测":
                reasons.append(f"复测单 {row.get('复测单号')} 还没有登记复测结论")
            if row.get("status") == "不合格":
                reasons.append(f"复测单 {row.get('复测单号')} 判定不合格且未完成整改")
    for row in valves_of_segment(segment_code):
        if row.get("status") == "检修中":
            reasons.append(f"阀门 {row.get('阀门编号')} 仍在检修中")
    return reasons


# ---------- 通知与用户 ----------

def notices_of_segment(segment_code: str) -> list[dict[str, Any]]:
    return records_of("notice", "管段编号", segment_code)


def scope_codes(scope: Any) -> list[str]:
    """把通知范围拆成用户编号列表；分隔符可以是顿号、逗号、分号或空格。"""
    raw = text(scope)
    for separator in SCOPE_SEPARATORS:
        raw = raw.replace(separator, "|")
    return [item for item in (part.strip() for part in raw.split("|")) if item]


def consumers_in_scope(scope: Any) -> list[dict[str, Any]]:
    found: list[dict[str, Any]] = []
    for code in scope_codes(scope):
        row = record("consumer", "用户编号", code)
        if row is not None and row not in found:
            found.append(row)
    return found


def quotas_of_consumer(consumer_code: str) -> list[dict[str, Any]]:
    return records_of("quota", "用户编号", consumer_code)


# ---------- 升级、报告、追溯 ----------

def escalations_of_leak(leak_code: str) -> list[dict[str, Any]]:
    return records_of("escalate", "报警单号", leak_code)


def open_escalation_of_leak(leak_code: str) -> dict[str, Any] | None:
    for row in escalations_of_leak(leak_code):
        if row.get("status") != "已关闭":
            return row
    return None


def reports_of_leak(leak_code: str) -> list[dict[str, Any]]:
    return records_of("report", "报警单号", leak_code)


def traces_of_leak(leak_code: str) -> list[dict[str, Any]]:
    return records_of("trace", "报警单号", leak_code)


# ---------- 监测设备与读数 ----------

def readings_of_device(device_code: str) -> list[dict[str, Any]]:
    return records_of("pressure", "采集设备", device_code)


def devices_of_node(node_code: str) -> list[dict[str, Any]]:
    return records_of("device", "所属节点", node_code)


def trusted_device(device_code: str) -> dict[str, Any] | None:
    """该设备当前可以采信读数；校准中或已停用的设备读数不采信。"""
    row = record("device", "设备编号", device_code)
    if row is not None and row.get("status") == "运行中":
        return row
    return None


# ---------- 值班 ----------

def pending_leaks() -> list[dict[str, Any]]:
    return [row for row in rows_of("leak") if row.get("status") == "待派单"]
