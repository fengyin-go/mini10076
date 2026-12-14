"""模块服务基类：登记与动作的骨架，业务差异留在各模块文件。

基类只负责三件事：按业务唯一键做登记幂等、按状态迁移表拦截跳级动作、把校验失败与
状态推进放在同一个事务里。具体的准入条件、字段归一、跨模块读写和关联数据由各模块
服务覆写 validate / normalize / before_create / after_create / validate_action /
apply / after / related。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.store import store


@dataclass
class WriteResult:
    """一次登记或动作的结果；失败时 entry 为空且 message 说明原因。"""

    ok: bool
    message: str
    entry: dict[str, Any] | None = None
    missing: list[str] = field(default_factory=list)
    replayed: bool = False


class BaseModuleService:
    MODULE = ""
    ENTITY = ""
    OPERATION_TERM = ""
    LIST_FIELDS: list[str] = []
    REQUIRED_FIELDS: list[str] = []
    STATUS_ORDER: list[str] = []
    KEY_FIELD = ""
    # 动作 -> (允许的来源状态, 目标状态)；来源状态为空元组表示不限制。
    TRANSITIONS: dict[str, tuple[tuple[str, ...], str]] = {}
    ABNORMAL_STATUSES: tuple[str, ...] = ()
    CLOSED_STATUSES: tuple[str, ...] = ()

    # ---------- 查询 ----------

    def list_entries(
        self,
        *,
        filters: dict[str, str] | None = None,
        keyword: str | None = None,
        status: str | None = None,
        page: int = 1,
        size: int = 20,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = list(store.rows(self.MODULE))
        for name, expected in (filters or {}).items():
            if name in self.LIST_FIELDS:
                rows = [
                    row for row in rows
                    if expected.casefold() in str(row.get(name, "")).casefold()
                ]
        if keyword and self.LIST_FIELDS:
            name = self.LIST_FIELDS[0]
            rows = [row for row in rows if keyword.casefold() in str(row.get(name, "")).casefold()]
        if status:
            rows = [row for row in rows if row.get("status") == status]
        total = len(rows)
        start = (page - 1) * size
        return rows[start:start + size], total

    def get_entry(self, entry_id: int) -> dict[str, Any] | None:
        return store.find(self.MODULE, entry_id)

    # ---------- 登记 ----------

    def validate(self, values: dict[str, Any]) -> list[str]:
        """登记校验：返回缺失或不合法的字段名，空列表表示可以继续。"""
        return [
            name for name in self.REQUIRED_FIELDS
            if not str(values.get(name) or "").strip()
        ]

    def normalize(self, values: dict[str, Any]) -> dict[str, Any]:
        """字段归一：只保留本模块的字段，None 落成空串，去掉首尾空白。"""
        return {
            name: ("" if values.get(name) is None else str(values.get(name)).strip())
            for name in self.LIST_FIELDS
        }

    def create_entry(self, values: dict[str, Any]) -> WriteResult:
        with store.transact():
            return self._create_entry(values)

    def _create_entry(self, values: dict[str, Any]) -> WriteResult:
        missing = self.validate(values)
        if missing:
            return WriteResult(False, f"登记校验未通过：{'、'.join(missing)}", missing=missing)
        if self.KEY_FIELD:
            existing = store.find_by(self.MODULE, self.KEY_FIELD, values.get(self.KEY_FIELD))
            if existing is not None:
                return WriteResult(
                    True,
                    f"{self.ENTITY} {existing[self.KEY_FIELD]} 已登记，按原记录返回",
                    entry=existing,
                    replayed=True,
                )
        clean = self.normalize(values)
        problem = self.before_create(clean)
        if problem:
            return WriteResult(False, problem)
        entry: dict[str, Any] = {"id": store.next_id(self.MODULE)}
        entry.update(clean)
        entry["status"] = self.STATUS_ORDER[0]
        self.refresh_flags(entry)
        store.rows(self.MODULE).append(entry)
        store.touch(self.MODULE)
        self.after_create(entry, clean)
        self.refresh_flags(entry)
        return WriteResult(True, f"{self.ENTITY}已登记", entry=entry)

    def before_create(self, values: dict[str, Any]) -> str | None:
        """登记准入；返回非空字符串表示拒绝并说明业务原因。"""
        return None

    def after_create(self, entry: dict[str, Any], values: dict[str, Any]) -> None:
        """登记成功后的跨模块写入。"""
        return None

    # ---------- 动作 ----------

    def run_action(
        self, entry_id: int, action: str, values: dict[str, Any] | None = None
    ) -> WriteResult:
        with store.transact():
            return self._run_action(entry_id, action, values or {})

    def _run_action(
        self, entry_id: int, action: str, values: dict[str, Any]
    ) -> WriteResult:
        entry = store.find(self.MODULE, entry_id)
        if entry is None:
            return WriteResult(False, f"{self.ENTITY} {entry_id} 不存在或已归档")
        move = self.TRANSITIONS.get(action)
        if move is None:
            return WriteResult(False, f"动作「{action}」不属于{self.ENTITY}可执行范围")
        allowed, target = move
        if allowed and entry.get("status") not in allowed:
            return WriteResult(
                False,
                f"{self.ENTITY}当前为「{entry.get('status')}」，不能执行「{action}」；"
                f"允许的来源状态：{'、'.join(allowed)}",
            )
        problem = self.validate_action(entry, action, values)
        if problem:
            return WriteResult(False, problem)
        entry["status"] = target
        store.touch(self.MODULE)
        self.apply(entry, action, values)
        self.after(entry, action, values)
        self.refresh_flags(entry)
        return WriteResult(True, f"{action}已完成", entry=entry)

    def validate_action(
        self, entry: dict[str, Any], action: str, values: dict[str, Any]
    ) -> str | None:
        """动作准入；返回非空字符串表示拒绝并说明业务原因。"""
        return None

    def apply(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        """动作生效后的本单字段补录。"""
        return None

    def after(self, entry: dict[str, Any], action: str, values: dict[str, Any]) -> None:
        """动作生效后的跨模块写入。"""
        return None

    # ---------- 关联与统计 ----------

    def related(self, entry: dict[str, Any]) -> dict[str, Any]:
        """本单在其它模块里的关联单号，供统计与追溯读取。"""
        return {}

    def refresh_flags(self, entry: dict[str, Any]) -> None:
        closed = self.CLOSED_STATUSES or (self.STATUS_ORDER[-1],)
        entry["pending"] = entry.get("status") not in closed
        entry["abnormal"] = entry.get("status") in self.ABNORMAL_STATUSES

    def domain_snapshot(self) -> dict[str, Any]:
        """返回本模块的状态统计与业务对象，供其他模块读取。"""
        rows = store.rows(self.MODULE)
        by_status = {
            status: sum(1 for row in rows if row.get("status") == status)
            for status in self.STATUS_ORDER
        }
        linked = sum(1 for row in rows if self.related(row))
        return {
            "module": self.MODULE,
            "entity": self.ENTITY,
            "artifact": f"{self.ENTITY}状态记录",
            "count": len(rows),
            "by_status": by_status,
            "linked": linked,
            "abnormal": sum(1 for row in rows if row.get("abnormal")),
        }
