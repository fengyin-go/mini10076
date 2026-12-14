"""模块记录持久化：一次事务里的改动整体提交，回执按内容指纹去重。

事务内读到的模块进入本次快照，只有被显式标记过的模块才在提交时写回；事务里抛出的
异常会让整批改动一起回滚，因此「主单落库、下游单没落库」这种半成品不会出现。

回执去重表与模块表在同一个事务里提交：同一个回执键第一次到达时登记内容指纹并生效，
再次到达且指纹相同则按重放处理（不重复写入），指纹不同则说明同一张回执被改过内容，
按冲突处理。
"""

from contextlib import closing, contextmanager
from contextvars import ContextVar
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import time

from app.seed import SEED_ROWS


class ConflictError(ValueError):
    """业务键或回执内容冲突：库里已经有一份互斥的记录。"""


class Store:
    def __init__(self):
        self.path = Path(os.environ.get("WORKBENCH_DB", "runtime/workbench.sqlite3"))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.unit = ContextVar("gas_repair_unit", default=None)
        with closing(self.connect()) as db, db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS modules (name TEXT PRIMARY KEY, records TEXT NOT NULL)"
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS receipts ("
                " receipt_key TEXT PRIMARY KEY, module TEXT NOT NULL,"
                " digest TEXT NOT NULL, applied REAL NOT NULL)"
            )
            db.executemany(
                "INSERT OR IGNORE INTO modules VALUES (?,?)",
                [
                    (name, json.dumps(rows, ensure_ascii=False))
                    for name, rows in SEED_ROWS.items()
                ],
            )

    def connect(self):
        return sqlite3.connect(self.path, timeout=10)

    @contextmanager
    def transact(self):
        """打开一个写事务；被 touch 过的模块在提交时整体写回。

        事务里读到的列表是同一份快照，跨模块的状态推进因此要么全部落库、要么全部不落库。
        事务内再次调用 `transact` 会直接复用外层事务，避免嵌套写锁。
        """
        if self.unit.get() is not None:
            yield
            return
        with closing(self.connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            snapshot: dict[str, list[dict]] = {}
            dirty: set[str] = set()
            token = self.unit.set((db, snapshot, dirty))
            try:
                yield
                for name in sorted(dirty):
                    db.execute(
                        "UPDATE modules SET records=? WHERE name=?",
                        (json.dumps(snapshot[name], ensure_ascii=False), name),
                    )
            finally:
                self.unit.reset(token)

    @staticmethod
    def read(db, module):
        row = db.execute(
            "SELECT records FROM modules WHERE name=?", (module,)
        ).fetchone()
        return json.loads(row[0]) if row else []

    def module_names(self):
        return sorted(SEED_ROWS)

    def rows(self, module):
        active = self.unit.get()
        if active:
            db, snapshot, _ = active
            if module not in snapshot:
                snapshot[module] = self.read(db, module)
            return snapshot[module]
        with closing(self.connect()) as db:
            return self.read(db, module)

    def touch(self, module):
        """声明本模块在当前事务里被改过，提交时写回。"""
        active = self.unit.get()
        if active:
            _, snapshot, dirty = active
            self.rows(module)
            dirty.add(module)

    def find(self, module, entry_id):
        return next((row for row in self.rows(module) if row["id"] == entry_id), None)

    def find_by(self, module, field, value):
        """按业务字段取值定位记录；编号前后空格不影响匹配。"""
        wanted = str(value or "").strip()
        if not wanted:
            return None
        return next(
            (
                row
                for row in self.rows(module)
                if str(row.get(field) or "").strip() == wanted
            ),
            None,
        )

    def find_all(self, module, field, value):
        wanted = str(value or "").strip()
        if not wanted:
            return []
        return [
            row
            for row in self.rows(module)
            if str(row.get(field) or "").strip() == wanted
        ]

    def next_id(self, module):
        return max((int(row.get("id", 0)) for row in self.rows(module)), default=0) + 1

    def require_free(self, module, field, value):
        """保证业务键在目标模块里只有一份；已有同键记录时抛出冲突。"""
        taken = self.find_by(module, field, value)
        if taken is not None:
            raise ConflictError(f"{module} 已存在 {field}={str(value).strip()}")
        return str(value).strip()

    def receipt(self, key, module, payload):
        """回执去重：同一个回执键只生效一次。

        首次到达登记内容指纹并返回 True；再次到达且指纹一致按重放返回 False；
        指纹不一致说明同一张回执被改过内容，抛出冲突。
        """
        active = self.unit.get()
        if not active:
            raise ConflictError("回执去重必须在写事务里调用")
        db, _, _ = active
        digest = hashlib.sha256(
            json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        row = db.execute(
            "SELECT digest FROM receipts WHERE receipt_key=?", (key,)
        ).fetchone()
        if row is not None:
            if row[0] != digest:
                raise ConflictError(f"回执 {key} 的内容与已生效的那一次不一致")
            return False
        db.execute(
            "INSERT INTO receipts(receipt_key, module, digest, applied) VALUES (?,?,?,?)",
            (key, module, digest, time.time()),
        )
        return True

    def settled(self, key):
        """该回执键是否已经生效过。"""
        active = self.unit.get()
        if active:
            db, _, _ = active
            return (
                db.execute(
                    "SELECT 1 FROM receipts WHERE receipt_key=?", (key,)
                ).fetchone()
                is not None
            )
        with closing(self.connect()) as db:
            return (
                db.execute(
                    "SELECT 1 FROM receipts WHERE receipt_key=?", (key,)
                ).fetchone()
                is not None
            )

    def overview(self):
        with closing(self.connect()) as db:
            modules = []
            for key, encoded in db.execute(
                "SELECT name, records FROM modules ORDER BY name"
            ):
                rows = json.loads(encoded)
                modules.append(
                    dict(
                        name=key,
                        created=len(rows),
                        pending=sum(bool(r.get("pending")) for r in rows),
                        abnormal=sum(bool(r.get("abnormal")) for r in rows),
                    )
                )
        cards = [{"label": "业务模块", "value": len(modules)}]
        for field, label in [
            ("created", "记录总数"),
            ("pending", "待处理"),
            ("abnormal", "异常量"),
        ]:
            cards.append({"label": label, "value": sum(row[field] for row in modules)})
        return {"cards": cards, "modules": modules}


store = Store()
