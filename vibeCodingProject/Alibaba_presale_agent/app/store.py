"""
交付记录存储 — SQLite（问答、来源、价格校验状态、👍/👎 反馈）
================================================================
每条回答即一条交付记录，供后台分析踩率、定位坏 case、迭代知识库与 prompt。
"""

import csv
import io
import json
import sqlite3
from datetime import datetime, timedelta

from .config import get_db_path

_SCHEMA = """
CREATE TABLE IF NOT EXISTS answers (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id      TEXT NOT NULL,
    question        TEXT NOT NULL,
    answer          TEXT NOT NULL,
    thinking        TEXT DEFAULT '',          -- 模型思考过程 reasoning_content
    sources_json    TEXT DEFAULT '[]',
    price_status    TEXT DEFAULT '',          -- ''|official|web|none|error
    price_audit     TEXT DEFAULT '',          -- ''|ok|mismatch:<金额|金额>（回答表格价格 vs 官方证据）
    tool_trace_json TEXT DEFAULT '[]',        -- 每次工具调用的 name/arguments/status/latency
    history_json    TEXT DEFAULT '[]',        -- 最近几轮脱敏对话（不存图片）
    image_count     INTEGER DEFAULT 0,        -- 本轮截图数量（不存原图）
    prompt_tokens    INTEGER,                  -- 回答模型用量（工具循环各轮累计）；未经 LLM/中断为 NULL
    cached_tokens    INTEGER,
    completion_tokens INTEGER,
    reasoning_tokens INTEGER,
    finish_reason    TEXT DEFAULT '',          -- ''|stop|tool_calls|length（截断）|aborted（用户中断）
    llm_model       TEXT DEFAULT '',
    latency_ms      INTEGER DEFAULT 0,
    client_ip       TEXT DEFAULT '',          -- 提问者 IP（反代场景取 X-Forwarded-For 首跳）
    user_agent      TEXT DEFAULT '',          -- 提问者 UA（用于区分人员/终端）
    interrupted     INTEGER DEFAULT 0,        -- 1 = 用户主动停止，仅保存已生成部分
    created_at      TEXT NOT NULL,            -- ISO 本地时间
    feedback        TEXT,                     -- 'up' | 'down' | NULL
    feedback_reason TEXT DEFAULT '',
    feedback_at     TEXT
);
CREATE INDEX IF NOT EXISTS idx_answers_created ON answers(created_at);
CREATE INDEX IF NOT EXISTS idx_answers_feedback ON answers(feedback);
CREATE INDEX IF NOT EXISTS idx_answers_session ON answers(session_id);
"""

# 老库补列：CREATE TABLE IF NOT EXISTS 不会给已存在的表加字段
_MIGRATIONS = {
    "thinking": "TEXT DEFAULT ''",
    "client_ip": "TEXT DEFAULT ''",
    "user_agent": "TEXT DEFAULT ''",
    "interrupted": "INTEGER DEFAULT 0",
    "price_audit": "TEXT DEFAULT ''",
    "tool_trace_json": "TEXT DEFAULT '[]'",
    "history_json": "TEXT DEFAULT '[]'",
    "image_count": "INTEGER DEFAULT 0",
    "prompt_tokens": "INTEGER",
    "cached_tokens": "INTEGER",
    "completion_tokens": "INTEGER",
    "reasoning_tokens": "INTEGER",
    "finish_reason": "TEXT DEFAULT ''",
}

# 依赖补列后才能建的索引（放在补列之后执行，否则老库报 no such column）
_POST_INDEXES = [
    "CREATE INDEX IF NOT EXISTS idx_answers_client_ip ON answers(client_ip)",
]


def _connect() -> sqlite3.Connection:
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db() -> None:
    conn = _connect()
    try:
        conn.executescript(_SCHEMA)
        cols = {r["name"] for r in conn.execute("PRAGMA table_info(answers)")}
        for name, decl in _MIGRATIONS.items():
            if name not in cols:
                conn.execute(f"ALTER TABLE answers ADD COLUMN {name} {decl}")
        for stmt in _POST_INDEXES:
            conn.execute(stmt)
        conn.commit()
    finally:
        conn.close()


def insert_answer(
    session_id: str,
    question: str,
    answer: str,
    sources: list,
    price_status: str,
    llm_model: str,
    latency_ms: int,
    thinking: str = "",
    client_ip: str = "",
    user_agent: str = "",
    interrupted: bool = False,
    price_audit: str = "",
    tool_trace: list | None = None,
    history: list | None = None,
    image_count: int = 0,
    usage: dict | None = None,
    finish_reason: str = "",
) -> int:
    """写入一条交付记录，返回 id（前端反馈凭此 id 关联）

    usage：{prompt_tokens, cached_tokens, completion_tokens, reasoning_tokens}，
    None 表示未采到（快路径未经 LLM、或用户中断时流已关闭）。
    """
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    conn = _connect()
    try:
        with conn:
            cur = conn.execute(
                """INSERT INTO answers
                   (session_id, question, answer, thinking, sources_json, price_status,
                    price_audit, tool_trace_json, history_json, image_count,
                    prompt_tokens, cached_tokens, completion_tokens, reasoning_tokens,
                    finish_reason,
                    llm_model, latency_ms, client_ip, user_agent, interrupted, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    session_id,
                    question,
                    answer,
                    thinking,
                    json.dumps(sources, ensure_ascii=False),
                    price_status,
                    price_audit,
                    json.dumps(tool_trace or [], ensure_ascii=False),
                    json.dumps(history or [], ensure_ascii=False),
                    image_count,
                    (usage or {}).get("prompt_tokens"),
                    (usage or {}).get("cached_tokens"),
                    (usage or {}).get("completion_tokens"),
                    (usage or {}).get("reasoning_tokens"),
                    finish_reason,
                    llm_model,
                    latency_ms,
                    client_ip,
                    user_agent,
                    1 if interrupted else 0,
                    now,
                ),
            )
            return cur.lastrowid
    finally:
        conn.close()


def add_feedback(
    answer_id: int, rating: str, reason: str = "", session_id: str | None = None
) -> bool:
    """记录 👍/👎；允许修改（误触可更正）。返回是否命中记录

    session_id：传入时必须是该记录自己的会话（空串直接判不命中）——否则任何人都能
    按递增 id 改写全部记录的赞踩与原因。None 表示不做会话校验（内部调用）。
    """
    if rating not in ("up", "down"):
        return False
    if session_id is not None and not session_id:
        return False
    now = datetime.now().astimezone().isoformat(timespec="seconds")
    sql = (
        """UPDATE answers
           SET feedback=?, feedback_reason=?, feedback_at=?
           WHERE id=?"""
    )
    params: list = [rating, reason[:1000], now, answer_id]
    if session_id is not None:
        sql += " AND session_id=?"
        params.append(session_id)
    conn = _connect()
    try:
        with conn:
            cur = conn.execute(sql, params)
            return cur.rowcount > 0
    finally:
        conn.close()


def stats() -> dict:
    """后台分析汇总"""
    conn = _connect()
    try:
        total = conn.execute("SELECT COUNT(*) c FROM answers").fetchone()["c"]
        up = conn.execute("SELECT COUNT(*) c FROM answers WHERE feedback='up'").fetchone()["c"]
        down = conn.execute("SELECT COUNT(*) c FROM answers WHERE feedback='down'").fetchone()["c"]
        official = conn.execute(
            "SELECT COUNT(*) c FROM answers WHERE price_status='official'"
        ).fetchone()["c"]
        audit_mismatch = conn.execute(
            "SELECT COUNT(*) c FROM answers WHERE price_audit LIKE 'mismatch%'"
        ).fetchone()["c"]
        avg = conn.execute("SELECT AVG(latency_ms) a FROM answers").fetchone()["a"] or 0
        week_ago = (datetime.now() - timedelta(days=7)).astimezone().isoformat(timespec="seconds")
        recent = conn.execute(
            "SELECT COUNT(*) c FROM answers WHERE created_at >= ?", (week_ago,)
        ).fetchone()["c"]
        interrupted = conn.execute(
            "SELECT COUNT(*) c FROM answers WHERE interrupted=1"
        ).fetchone()["c"]
    finally:
        conn.close()
    return {
        "total": total,
        "up": up,
        "down": down,
        "down_rate": round(down / total * 100, 1) if total else 0.0,
        "price_official_verified": official,
        "price_audit_mismatch": audit_mismatch,
        "avg_latency_ms": int(avg),
        "recent_7d": recent,
        "interrupted": interrupted,
    }


def list_answers(
    limit: int = 50,
    offset: int = 0,
    rating: str | None = None,
    q: str | None = None,
) -> list[dict]:
    """后台列表查询：可按反馈类型/关键词过滤"""
    sql = "SELECT * FROM answers"
    where: list[str] = []
    params: list = []
    if rating in ("up", "down"):
        where.append("feedback = ?")
        params.append(rating)
    if q:
        where.append(
            "(question LIKE ? OR answer LIKE ? OR thinking LIKE ? OR client_ip LIKE ?)"
        )
        params.extend([f"%{q}%"] * 4)
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY id DESC LIMIT ? OFFSET ?"
    params.extend([limit, offset])

    conn = _connect()
    try:
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    items = []
    for r in rows:
        item = dict(r)
        try:
            item["sources"] = json.loads(item.pop("sources_json") or "[]")
        except Exception:
            item["sources"] = []
        items.append(item)
    return items


def _csv_safe(v) -> str:
    """CSV 公式注入防护：单元格以 = + @ 开头，或以「-数字 / -字母 / -(」开头时，
    Excel 会把它当公式执行。提问、回答、点踩原因、User-Agent 都来自匿名访客，
    导出后在管理员的本机 Excel 里触发。前置单引号使其按文本处理；
    Markdown 列表项（"- 文字"）不会被改写。"""
    s = "" if v is None else str(v)
    if not s:
        return s
    head, nxt = s[0], s[1:2]
    formula_like = (
        head in ("=", "+", "@", "\t", "\r")
        or (
            head == "-"
            and bool(nxt)
            and (nxt.isdigit() or nxt == "(" or "a" <= nxt <= "z" or "A" <= nxt <= "Z")
        )
    )
    return "'" + s if formula_like else s


def export_csv() -> str:
    """全量导出 CSV（后台离线分析用）"""
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT id, session_id, client_ip, user_agent, question, answer, thinking,"
            " price_status, price_audit, tool_trace_json, history_json, image_count, llm_model, latency_ms, interrupted, created_at, feedback,"
            " feedback_reason, feedback_at, sources_json, prompt_tokens, cached_tokens,"
            " completion_tokens, reasoning_tokens, finish_reason"
            " FROM answers ORDER BY id"
        ).fetchall()
    finally:
        conn.close()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["id", "session_id", "client_ip", "user_agent", "question", "answer",
         "thinking", "price_status", "price_audit", "tool_trace", "history", "image_count",
         "llm_model", "latency_ms", "interrupted",
         "created_at", "feedback", "feedback_reason", "feedback_at", "sources",
         "prompt_tokens", "cached_tokens", "completion_tokens", "reasoning_tokens",
         "finish_reason"]
    )
    for r in rows:
        writer.writerow([_csv_safe(v) for v in r])
    return buf.getvalue()
