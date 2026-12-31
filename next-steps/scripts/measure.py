#!/usr/bin/env python3
"""Read-only Stage 1 measurement script for Next steps cards.

Commands:
  picks    Refresh local pick-record.jsonl from openbot.db and print hit rates.
  missing  Count due, shown, missing, and unknown optional cards across active agents.

Strictly read-only against openbot.db (?mode=ro + PRAGMA query_only = ON).
Never stores or prints step, question, message, or typed-answer text.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from typing import Any
from urllib.parse import quote

def default_paths(platform: str | None = None, home: Path | None = None) -> tuple[Path, Path]:
    """Return (default_db_path, default_next_steps_dir) for the given OS platform."""
    plat = platform if platform is not None else sys.platform
    user_home = home if home is not None else Path.home()
    if plat == "darwin":
        openbot_home = user_home
        db_path = user_home / "Library/Application Support/OpenBot/openbot.db"
    else:
        openbot_home = Path("/var/lib/openbot")
        db_path = openbot_home / ".config/OpenBot/openbot.db"
    next_steps_dir = openbot_home / "OpenBot/Shared/tools/next-steps"
    return db_path, next_steps_dir


OPENBOT_HOME = Path.home() if sys.platform == "darwin" else Path("/var/lib/openbot")
DEFAULT_DB, DEFAULT_NEXT_STEPS_DIR = default_paths()
DEFAULT_RECORD = DEFAULT_NEXT_STEPS_DIR / "pick-record.jsonl"
DEFAULT_STATE = DEFAULT_NEXT_STEPS_DIR / "state"
DEFAULT_ALWAYS_ON = DEFAULT_NEXT_STEPS_DIR / "always-on"
DEFAULT_OWNER_ID_FILE = DEFAULT_NEXT_STEPS_DIR / "owner-id"

JEV_SCORE_RE = re.compile(r"\(Jev\s+(\d+)/100\)\s*$")
UNSCORED_RE = re.compile(r"\(unscored\)\s*$")

VISIBLE_THREAD_ITEM_TYPES = frozenset({"final_answer", "agentMessage", "commentary", None})
ANSWER_TEXT_THREAD_ITEM_TYPES = frozenset({"final_answer", "agentMessage", None})
NON_OWNER_THREAD_ITEM_TYPES = frozenset({"routine", "channel_resume", "agent_welcome", "agent-exchange"})
KNOWN_NO_ANSWER_STATUSES = frozenset({"pending", "cancelled", "expired", "skipped"})
ORANGE_QUESTION_HEX = "#d9480f"


def _has_orange_question(text: Any) -> bool:
    return isinstance(text, str) and ORANGE_QUESTION_HEX in text.lower()


def connect_ro(db_path: Path | str) -> sqlite3.Connection:
    """Open SQLite database strictly read-only without immutable=1."""
    resolved = Path(db_path).resolve()
    uri = f"file:{quote(resolved.as_posix(), safe='/')}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    conn.execute("PRAGMA query_only = ON;")
    return conn


def _parse_json_safe(raw: str | None) -> dict[str, Any] | None:
    if not raw:
        return None
    try:
        parsed = json.loads(raw)
    except (TypeError, ValueError):
        return None
    return parsed if isinstance(parsed, dict) else None


def _parse_timestamp(value: str | None) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if not text:
        return None
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _safe_status_token(value: Any) -> str:
    if isinstance(value, str):
        low = value.strip().lower()
        if low in KNOWN_NO_ANSWER_STATUSES:
            return low
    return "unknown"


def _extract_optional_card(question_prompt: Any) -> dict[str, Any] | None:
    """Return parsed optional Next steps card metadata, or None if not an optional card.

    Never returns option text, question text, or typed-answer text.
    """
    if not isinstance(question_prompt, dict):
        return None
    questions = question_prompt.get("questions")
    if not isinstance(questions, list) or not questions:
        return None
    first = questions[0]
    if not isinstance(first, dict):
        return None

    header = first.get("header")
    qid = first.get("id")
    if header != "Next steps" and qid != "next-steps":
        return None

    raw_options = first.get("options")
    if not isinstance(raw_options, list) or not raw_options:
        return None

    labels = [
        o.get("label") if isinstance(o, dict) and isinstance(o.get("label"), str) else ""
        for o in raw_options
    ]
    has_dismiss = bool(labels) and labels[-1] == "Dismiss"
    has_score_tag = any(bool(JEV_SCORE_RE.search(lbl) or UNSCORED_RE.search(lbl)) for lbl in labels)
    if not (has_dismiss or has_score_tag):
        return None

    action_labels = [lbl for lbl in labels if lbl != "Dismiss"]
    scores: list[int] = []
    saw_jev = False
    for lbl in action_labels:
        match = JEV_SCORE_RE.search(lbl)
        if match:
            saw_jev = True
            scores.append(int(match.group(1)))

    scored = "jev" if saw_jev else "unscored"
    outcome = _classify_outcome(question_prompt.get("resolution"), qid, action_labels)
    return {
        "scored": scored,
        "scores": scores,
        "outcome": outcome,
    }


def _find_response(responses: Any, qid: Any) -> dict[str, Any] | None:
    if isinstance(responses, dict):
        if isinstance(qid, str) and isinstance(responses.get(qid), dict):
            return responses[qid]
        for val in responses.values():
            if isinstance(val, dict):
                return val
        return None
    if isinstance(responses, list):
        for item in responses:
            if isinstance(item, dict) and item.get("questionId") == qid:
                return item
        for item in responses:
            if isinstance(item, dict):
                return item
    return None


def _classify_outcome(resolution: Any, qid: Any, action_labels: list[str]) -> str:
    if resolution is None:
        return "no_answer:pending"
    if not isinstance(resolution, dict):
        return "no_answer:unknown"

    res_status = resolution.get("status")
    if res_status != "answered":
        return f"no_answer:{_safe_status_token(res_status)}"

    resp = _find_response(resolution.get("responses"), qid)
    if not isinstance(resp, dict):
        return "no_answer:skipped"

    resp_status = resp.get("status")
    if resp_status != "answered":
        return f"no_answer:{_safe_status_token(resp_status)}"

    answers = resp.get("answers")
    if not isinstance(answers, list) or not answers or not isinstance(answers[0], str):
        return "no_answer:skipped"

    answer = answers[0]
    if answer == "Dismiss":
        return "dismissed"
    for idx, label in enumerate(action_labels):
        if answer == label:
            return f"picked_place_{idx + 1}"
    return "typed"


def _is_real_pick_or_typed(outcome: str) -> bool:
    return outcome.startswith("picked_place_") or outcome == "typed"


def _load_active_agents(conn: sqlite3.Connection) -> dict[str, str]:
    agents: dict[str, str] = {}
    cur = conn.execute("SELECT agent_id, agent_json FROM projection_agents")
    for agent_id, agent_json in cur.fetchall():
        data = _parse_json_safe(agent_json) or {}
        if data.get("archived"):
            continue
        name = data.get("name")
        agents[str(agent_id)] = str(name) if isinstance(name, str) and name else str(agent_id)
    return agents


def _collect_optional_cards_from_db(conn: sqlite3.Connection) -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}

    # 1. Thread optional Next steps cards
    thread_rows = conn.execute(
        """
        SELECT m.message_id, m.created_at, m.message_json, t.agent_id
        FROM projection_thread_messages m
        JOIN projection_threads t ON t.thread_id = m.thread_id
        WHERE m.item_type = 'question_prompt'
        """
    ).fetchall()
    for message_id, created_at, message_json, agent_id in thread_rows:
        data = _parse_json_safe(message_json)
        if not data:
            continue
        parsed = _extract_optional_card(data.get("questionPrompt"))
        if not parsed:
            continue
        card_id = str(message_id)
        records[card_id] = {
            "time": str(created_at or data.get("createdAt") or ""),
            "agent_id": str(agent_id),
            "surface": "thread",
            "card_id": card_id,
            "scored": parsed["scored"],
            "scores": parsed["scores"],
            "outcome": parsed["outcome"],
        }

    # 2. Channel optional Next steps cards (prefer surface="channel" when card_id is in both tables)
    task_owners: dict[str, str] = {}
    for task_id, task_json in conn.execute("SELECT task_id, task_json FROM projection_channel_tasks").fetchall():
        tdata = _parse_json_safe(task_json)
        if tdata and isinstance(tdata.get("ownerAgentId"), str):
            task_owners[str(task_id)] = tdata["ownerAgentId"]

    channel_rows = conn.execute(
        """
        SELECT message_id, message_json
        FROM projection_channel_messages
        WHERE message_id LIKE 'question-prompt:%'
           OR json_extract(message_json, '$.message.questionPrompt') IS NOT NULL
           OR json_extract(message_json, '$.questionPrompt') IS NOT NULL
        """
    ).fetchall()
    for message_id, message_json in channel_rows:
        data = _parse_json_safe(message_json)
        if not data:
            continue
        msg = data.get("message") if isinstance(data.get("message"), dict) else {}
        qp = msg.get("questionPrompt") or data.get("questionPrompt")
        parsed = _extract_optional_card(qp)
        if not parsed:
            continue
        author = data.get("author") if isinstance(data.get("author"), dict) else {}
        agent_id = ""
        if author.get("kind") == "agent" and isinstance(author.get("id"), str):
            agent_id = author["id"]
        elif isinstance(data.get("taskId"), str):
            agent_id = task_owners.get(data["taskId"], "")
        ts = msg.get("createdAt") or data.get("createdAt") or ""
        card_id = str(message_id)
        records[card_id] = {
            "time": str(ts),
            "agent_id": str(agent_id),
            "surface": "channel",
            "card_id": card_id,
            "scored": parsed["scored"],
            "scores": parsed["scores"],
            "outcome": parsed["outcome"],
        }

    return records


def _load_existing_record(record_path: Path) -> dict[str, dict[str, Any]]:
    existing: dict[str, dict[str, Any]] = {}
    if not record_path.exists():
        return existing
    with record_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            entry = _parse_json_safe(line)
            if not entry:
                continue
            surface = entry.get("surface")
            card_id = entry.get("card_id")
            if isinstance(surface, str) and isinstance(card_id, str):
                prev = existing.get(card_id)
                if prev is not None and prev.get("surface") == "channel" and surface != "channel":
                    continue
                existing[card_id] = {
                    "time": str(entry.get("time") or ""),
                    "agent_id": str(entry.get("agent_id") or ""),
                    "surface": surface,
                    "card_id": card_id,
                    "scored": "jev" if entry.get("scored") == "jev" else "unscored",
                    "scores": [int(s) for s in entry.get("scores", []) if isinstance(s, int)],
                    "outcome": str(entry.get("outcome") or "no_answer:unknown"),
                }
    return existing


def _write_record_atomic(record_path: Path, entries: list[dict[str, Any]]) -> None:
    record_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=record_path.parent,
            prefix=".pick-record.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = tmp.name
            os.chmod(tmp_path, 0o600)
            for entry in entries:
                tmp.write(json.dumps(entry, sort_keys=True) + "\n")
            tmp.flush()
            os.fsync(tmp.fileno())
        os.chmod(tmp_path, 0o600)
        os.replace(tmp_path, record_path)
    except Exception:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
        raise


def _pct(num: int, den: int) -> str:
    if den <= 0:
        return "0.0%"
    return f"{(100.0 * num / den):.1f}%"


def run_picks(db_path: Path, record_path: Path) -> dict[str, Any]:
    with connect_ro(db_path) as conn:
        fresh = _collect_optional_cards_from_db(conn)

    merged = _load_existing_record(record_path)
    for card_id, entry in fresh.items():
        prev = merged.get(card_id)
        if prev is not None and prev.get("surface") == "channel" and entry.get("surface") != "channel":
            entry = dict(entry, surface="channel")
        merged[card_id] = entry
    ordered = sorted(merged.values(), key=lambda e: (e["time"], e["surface"], e["card_id"]))
    _write_record_atomic(record_path, ordered)

    total = len(ordered)
    picked = 0
    by_place: Counter[int] = Counter()
    outcomes: Counter[str] = Counter()
    low_total = low_picked = 0
    high_total = high_picked = 0
    unscored_total = unscored_picked = 0

    for entry in ordered:
        outcome = entry["outcome"]
        outcomes[outcome] += 1
        is_pick = outcome.startswith("picked_place_")
        if is_pick:
            picked += 1
            try:
                place = int(outcome.rsplit("_", 1)[1])
                by_place[place] += 1
            except ValueError:
                pass

        if entry["scored"] == "jev" and entry["scores"]:
            best = max(entry["scores"])
            if best < 50:
                low_total += 1
                if is_pick:
                    low_picked += 1
            else:
                high_total += 1
                if is_pick:
                    high_picked += 1
        else:
            unscored_total += 1
            if is_pick:
                unscored_picked += 1

    return {
        "total": total,
        "picked": picked,
        "by_place": dict(by_place),
        "outcomes": dict(outcomes),
        "best_below_50": (low_picked, low_total),
        "best_50_plus": (high_picked, high_total),
        "unscored": (unscored_picked, unscored_total),
        "record_path": str(record_path),
    }


def format_picks_report(summary: dict[str, Any]) -> str:
    total = summary["total"]
    picked = summary["picked"]
    by_place = summary["by_place"]
    outcomes = summary["outcomes"]
    low_p, low_t = summary["best_below_50"]
    high_p, high_t = summary["best_50_plus"]
    unsc_p, unsc_t = summary["unscored"]

    dismissed = outcomes.get("dismissed", 0)
    typed = outcomes.get("typed", 0)
    no_answer = sum(v for k, v in outcomes.items() if k.startswith("no_answer:"))

    lines = [
        f"Record: {summary['record_path']} ({total} cards)",
        f"Overall hit rate: {picked}/{total} ({_pct(picked, total)})",
        f"Outcomes: picked={picked}, dismissed={dismissed}, typed={typed}, no_answer={no_answer}",
        "By place:",
    ]
    places = sorted(set(by_place.keys()) | {1, 2, 3})
    for place in places:
        cnt = by_place.get(place, 0)
        lines.append(f"  place {place}: {cnt}/{total} ({_pct(cnt, total)} of cards, {_pct(cnt, picked)} of picks)")

    lines.extend(
        [
            "By best score:",
            f"  below 50: {low_p}/{low_t} ({_pct(low_p, low_t)})",
            f"  50 or more: {high_p}/{high_t} ({_pct(high_p, high_t)})",
            f"  unscored: {unsc_p}/{unsc_t} ({_pct(unsc_p, unsc_t)})",
        ]
    )
    return "\n".join(lines)


def _read_switch_config(state_path: Path, always_on_path: Path) -> tuple[bool, set[str], datetime | None]:
    mtimes: list[datetime] = []

    if state_path.exists():
        st = state_path.stat()
        mtimes.append(datetime.fromtimestamp(st.st_mtime, timezone.utc))
        switch_on = state_path.read_bytes() == b"ON\n"
    else:
        switch_on = True

    always_on: set[str] = set()
    if always_on_path.exists():
        st = always_on_path.stat()
        mtimes.append(datetime.fromtimestamp(st.st_mtime, timezone.utc))
        for raw_line in always_on_path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = raw_line.strip()
            if line and not line.startswith("#"):
                always_on.add(line)

    known_since = max(mtimes) if mtimes else None
    return switch_on, always_on, known_since


def _check_switch_eligibility(
    agent_id: str,
    ts: datetime | None,
    switch_on: bool,
    always_on: set[str],
    known_since: datetime | None,
) -> str:
    """Return 'due', 'off', or 'unknown_past_switch_state'."""
    if known_since is None or ts is None or ts < known_since:
        return "unknown_past_switch_state"
    if switch_on or agent_id in always_on:
        return "due"
    return "off"


def _evaluate_segments(
    segments: list[dict[str, Any]],
    agent_id: str,
    switch_on: bool,
    always_on: set[str],
    known_since: datetime | None,
    stats: dict[str, dict[str, int]],
    unknown_reasons: Counter[str],
    orange_counts: dict[str, int],
) -> None:
    for seg in segments:
        has_visible = seg["has_visible_answer"]
        has_required = seg["has_required_card"]
        has_optional = seg["has_optional_card"]
        has_orange = seg.get("has_orange_question", False)
        ts = seg["ts"]

        if not has_visible and not has_optional:
            continue
        if has_required and not has_optional:
            continue

        elig = _check_switch_eligibility(agent_id, ts, switch_on, always_on, known_since)
        if elig == "off":
            continue
        if elig != "due":
            stats[agent_id]["unknown"] += 1
            unknown_reasons[elig] += 1
            continue

        if has_orange and not has_optional:
            orange_counts["excluded"] += 1
            continue

        stats[agent_id]["due"] += 1
        if has_optional:
            stats[agent_id]["shown"] += 1
            if has_orange:
                orange_counts["shown_with_orange"] += 1
        else:
            stats[agent_id]["missing"] += 1


def _segment_messages_thread(
    messages: list[tuple[str, str | None, str, str | None]],
    fallback_ts: datetime | None,
) -> list[dict[str, Any]]:
    """Segment a thread turn's messages at each non-Dismiss answered optional Next steps card."""
    segments: list[dict[str, Any]] = []
    current = {
        "has_visible_answer": False,
        "has_required_card": False,
        "has_optional_card": False,
        "has_orange_question": False,
        "ts": None,
    }
    closed_by_non_pick = False

    for author, item_type, created_at, message_json in messages:
        if closed_by_non_pick:
            continue
        data = _parse_json_safe(message_json) or {}
        ts = _parse_timestamp(created_at) or _parse_timestamp(data.get("createdAt"))

        if author == "assistant" and item_type in VISIBLE_THREAD_ITEM_TYPES:
            current["has_visible_answer"] = True
            if ts is not None:
                current["ts"] = ts
            if item_type in ANSWER_TEXT_THREAD_ITEM_TYPES and _has_orange_question(data.get("text")):
                current["has_orange_question"] = True

        if data.get("uiBlock") is not None:
            current["has_required_card"] = True
            if ts is not None and current["ts"] is None:
                current["ts"] = ts

        if item_type == "question_prompt":
            qp = data.get("questionPrompt")
            opt = _extract_optional_card(qp)
            if opt is not None:
                current["has_optional_card"] = True
                if ts is not None:
                    current["ts"] = ts
                if _is_real_pick_or_typed(opt["outcome"]):
                    if current["ts"] is None:
                        current["ts"] = fallback_ts
                    segments.append(current)
                    current = {
                        "has_visible_answer": False,
                        "has_required_card": False,
                        "has_optional_card": False,
                        "has_orange_question": False,
                        "ts": None,
                    }
                else:
                    if current["ts"] is None:
                        current["ts"] = fallback_ts
                    segments.append(current)
                    current = {
                        "has_visible_answer": False,
                        "has_required_card": False,
                        "has_optional_card": False,
                        "has_orange_question": False,
                        "ts": None,
                    }
                    closed_by_non_pick = True
            else:
                current["has_required_card"] = True
                if ts is not None and current["ts"] is None:
                    current["ts"] = ts

    if not closed_by_non_pick:
        if current["ts"] is None:
            current["ts"] = fallback_ts
        segments.append(current)

    return segments


def _segment_messages_channel(
    messages: list[tuple[str, dict[str, Any]]],
    owner_agent_id: str,
) -> list[dict[str, Any]]:
    """Segment a channel root task's messages at each non-Dismiss answered optional Next steps card."""
    segments: list[dict[str, Any]] = []
    current = {
        "has_visible_answer": False,
        "has_required_card": False,
        "has_optional_card": False,
        "has_orange_question": False,
        "ts": None,
    }
    closed_by_non_pick = False

    for mid, data in messages:
        if closed_by_non_pick:
            continue
        msg = data.get("message") if isinstance(data.get("message"), dict) else {}
        ts = _parse_timestamp(msg.get("createdAt") or data.get("createdAt"))
        author = data.get("author") if isinstance(data.get("author"), dict) else {}
        superseded = bool(data.get("superseded"))

        qp = msg.get("questionPrompt") or data.get("questionPrompt")
        if qp is not None or mid.startswith("question-prompt:"):
            opt = _extract_optional_card(qp)
            if opt is not None:
                current["has_optional_card"] = True
                if ts is not None:
                    current["ts"] = ts
                if _is_real_pick_or_typed(opt["outcome"]):
                    segments.append(current)
                    current = {
                        "has_visible_answer": False,
                        "has_required_card": False,
                        "has_optional_card": False,
                        "has_orange_question": False,
                        "ts": None,
                    }
                else:
                    segments.append(current)
                    current = {
                        "has_visible_answer": False,
                        "has_required_card": False,
                        "has_optional_card": False,
                        "has_orange_question": False,
                        "ts": None,
                    }
                    closed_by_non_pick = True
            else:
                current["has_required_card"] = True
                if ts is not None and current["ts"] is None:
                    current["ts"] = ts
            continue

        if msg.get("uiBlock") is not None or data.get("uiBlock") is not None:
            current["has_required_card"] = True
            if ts is not None and current["ts"] is None:
                current["ts"] = ts

        if (
            not superseded
            and author.get("kind") == "agent"
            and author.get("id") == owner_agent_id
            and ":narration:" not in mid
        ):
            current["has_visible_answer"] = True
            if ts is not None:
                current["ts"] = ts
            text = msg.get("text") if isinstance(msg.get("text"), str) else data.get("text")
            if _has_orange_question(text):
                current["has_orange_question"] = True

    if not closed_by_non_pick:
        segments.append(current)

    return segments


def resolve_owner_id(owner_id: str | None, owner_id_file: Path | None = None) -> str:
    """Resolve owner member ID from --owner-id first, else a one-line owner-id file."""
    if isinstance(owner_id, str) and owner_id.strip():
        return owner_id.strip()
    path = owner_id_file if owner_id_file is not None else DEFAULT_OWNER_ID_FILE
    if path.exists() and path.is_file():
        lines = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if len(lines) == 1:
            return lines[0]
        if len(lines) > 1:
            raise ValueError("Owner ID file must contain exactly one non-empty line.")
    raise ValueError(
        "Owner ID is required: pass --owner-id or create a one-line owner-id file beside the ledger."
    )


def run_missing(
    db_path: Path,
    state_path: Path,
    always_on_path: Path,
    owner_id: str | None = None,
    owner_id_file: Path | None = None,
) -> dict[str, Any]:
    resolved_owner_id = resolve_owner_id(owner_id, owner_id_file)
    switch_on, always_on, known_since = _read_switch_config(state_path, always_on_path)

    with connect_ro(db_path) as conn:
        active_agents = _load_active_agents(conn)
        stats: dict[str, dict[str, int]] = {
            aid: {"due": 0, "shown": 0, "missing": 0, "unknown": 0}
            for aid in active_agents
        }
        unknown_reasons: Counter[str] = Counter()
        orange_counts = {"excluded": 0, "shown_with_orange": 0}

        # --- Preload channel messages & tasks so channel-backing turns are excluded from thread loop ---
        tasks_by_id: dict[str, dict[str, Any]] = {}
        for task_id, channel_id, task_json in conn.execute(
            "SELECT task_id, channel_id, task_json FROM projection_channel_tasks"
        ).fetchall():
            tdata = _parse_json_safe(task_json)
            if tdata is not None:
                tdata["_channel_id"] = str(channel_id)
                tasks_by_id[str(task_id)] = tdata

        ch_msgs_by_id: dict[tuple[str, str], dict[str, Any]] = {}
        ch_msgs_by_task: dict[str, list[tuple[int, str, dict[str, Any]]]] = defaultdict(list)
        all_ch_qp: list[tuple[str, str, dict[str, Any]]] = []
        channel_turn_ids: set[str] = set()

        for channel_id, message_id, sequence, message_json in conn.execute(
            "SELECT channel_id, message_id, sequence, message_json FROM projection_channel_messages"
        ).fetchall():
            data = _parse_json_safe(message_json)
            if data is None:
                continue
            cid = str(channel_id)
            mid = str(message_id)
            ch_msgs_by_id[(cid, mid)] = data
            tid = data.get("taskId")
            if isinstance(tid, str) and tid:
                ch_msgs_by_task[tid].append((int(sequence), mid, data))
            msg = data.get("message") if isinstance(data.get("message"), dict) else {}
            ch_turn_id = msg.get("turnId") or data.get("turnId")
            if isinstance(ch_turn_id, str) and ch_turn_id:
                channel_turn_ids.add(ch_turn_id)
            if mid.endswith(":assistant") or mid.endswith(":plan") or ":narration:" in mid:
                prefix = mid.split(":", 1)[0]
                if prefix:
                    channel_turn_ids.add(prefix)
            if mid.startswith("question-prompt:") or msg.get("questionPrompt") is not None or data.get("questionPrompt") is not None:
                all_ch_qp.append((cid, mid, data))

        # --- 1. Direct chats & agent threads ---
        agent_mailbox_turns: set[str] = set()
        for (turn_id,) in conn.execute(
            """
            SELECT DISTINCT d.turn_id
            FROM projection_deliveries d
            JOIN projection_mailbox_messages m ON m.message_id = d.message_id
            WHERE d.turn_id IS NOT NULL AND m.sender_kind = 'agent'
            """
        ).fetchall():
            agent_mailbox_turns.add(str(turn_id))

        turns = conn.execute(
            """
            SELECT
                tu.turn_id,
                tu.thread_id,
                tu.status,
                tu.completed_at,
                th.agent_id,
                th.active_turn_id,
                at.origin,
                at.routine_id,
                at.workflow_id
            FROM projection_turns tu
            JOIN projection_threads th ON th.thread_id = tu.thread_id
            LEFT JOIN projection_agent_threads at ON at.thread_id = tu.thread_id
            WHERE tu.status = 'completed'
            """
        ).fetchall()

        msgs_by_turn: dict[str, list[tuple[str, str | None, str, str | None]]] = defaultdict(list)
        for turn_id, author, item_type, created_at, message_json in conn.execute(
            """
            SELECT turn_id, author, item_type, created_at, message_json
            FROM projection_thread_messages
            WHERE turn_id IS NOT NULL
            ORDER BY turn_id, ordinal, created_at, message_id
            """
        ).fetchall():
            msgs_by_turn[str(turn_id)].append((str(author), item_type, str(created_at or ""), message_json))

        for (
            turn_id,
            _thread_id,
            _status,
            completed_at,
            agent_id,
            active_turn_id,
            origin,
            routine_id,
            workflow_id,
        ) in turns:
            agent_id = str(agent_id)
            if agent_id not in active_agents:
                continue
            if active_turn_id == turn_id:
                continue
            if str(turn_id) in channel_turn_ids:
                continue
            if routine_id is not None or workflow_id is not None:
                continue

            tmsgs = msgs_by_turn.get(str(turn_id), [])
            if not tmsgs:
                continue

            # Exclude routine / system / bot-exchange triggers
            if any(it in NON_OWNER_THREAD_ITEM_TYPES for _a, it, _c, _mj in tmsgs):
                continue

            user_msgs = [(c, mj) for a, it, c, mj in tmsgs if a == "user" and it is None]
            has_visible_or_opt = any(
                (a == "assistant" and it in VISIBLE_THREAD_ITEM_TYPES) or it == "question_prompt"
                for a, it, _c, _mj in tmsgs
            )
            if not has_visible_or_opt:
                continue

            if not user_msgs:
                # Bot or system-only turn (e.g. agent mailbox delivery without user row)
                continue

            # Classify sender of the turn's user message(s)
            sender_state = "verified_owner"
            for _c, mj in user_msgs:
                data = _parse_json_safe(mj) or {}
                source = data.get("source")
                sender_member = data.get("senderMember")
                sender_id = sender_member.get("id") if isinstance(sender_member, dict) else None
                if source == "user" and sender_id == resolved_owner_id:
                    continue
                if sender_id is None:
                    if str(turn_id) in agent_mailbox_turns:
                        sender_state = "mixed_turn_agent_mailbox"
                    else:
                        sender_state = "missing_sender_member"
                    break
                sender_state = "unknown_sender"
                break

            if sender_state != "verified_owner":
                # In bot-opened threads (origin == 'agent', no routine), non-owner turns are bot turns, not unknown
                if origin == "agent":
                    continue
                stats[agent_id]["unknown"] += 1
                unknown_reasons[sender_state] += 1
                continue

            fallback_ts = _parse_timestamp(completed_at)
            segments = _segment_messages_thread(tmsgs, fallback_ts)
            _evaluate_segments(
                segments, agent_id, switch_on, always_on, known_since, stats, unknown_reasons, orange_counts
            )

        # --- 2. Channels ---

        # Check for unlinked channel optional cards whose taskId cannot be traced to a root task
        for _cid, _mid, data in all_ch_qp:
            msg = data.get("message") if isinstance(data.get("message"), dict) else {}
            qp = msg.get("questionPrompt") or data.get("questionPrompt")
            if _extract_optional_card(qp) is None:
                continue
            tid = data.get("taskId")
            task = tasks_by_id.get(tid) if isinstance(tid, str) else None
            root_id = task.get("rootTaskId") if isinstance(task, dict) else None
            root_task = tasks_by_id.get(root_id) if isinstance(root_id, str) else task
            if not isinstance(root_task, dict) or root_task.get("parentTaskId") is not None:
                author = data.get("author") if isinstance(data.get("author"), dict) else {}
                aid = str(author.get("id") or "")
                if author.get("kind") == "agent" and aid in active_agents:
                    stats[aid]["unknown"] += 1
                    unknown_reasons["unlinked_channel_card"] += 1

        for task_id, task in tasks_by_id.items():
            if task.get("parentTaskId") is not None:
                continue
            if task.get("state") != "completed":
                continue
            agent_id = str(task.get("ownerAgentId") or "")
            if agent_id not in active_agents:
                continue

            cid = task["_channel_id"]
            req_id = task.get("requestMessageId")
            req_msg = ch_msgs_by_id.get((cid, str(req_id))) if isinstance(req_id, str) else None
            if req_msg is None:
                stats[agent_id]["unknown"] += 1
                unknown_reasons["missing_channel_request"] += 1
                continue

            author = req_msg.get("author") if isinstance(req_msg.get("author"), dict) else {}
            kind = author.get("kind")
            aid = str(author.get("id") or "")
            if kind in ("agent", "coordinator"):
                continue
            if kind == "member" and aid.startswith("agent:"):
                continue
            if kind == "member" and aid.startswith("routine:"):
                continue
            if not (kind == "member" and aid == resolved_owner_id):
                stats[agent_id]["unknown"] += 1
                unknown_reasons["unknown_channel_sender"] += 1
                continue

            task_msgs = [
                (mid, d)
                for _seq, mid, d in sorted(ch_msgs_by_task.get(task_id, []), key=lambda x: (x[0], x[1]))
                if mid != req_id
            ]
            if not task_msgs:
                continue

            segments = _segment_messages_channel(task_msgs, agent_id)
            _evaluate_segments(
                segments, agent_id, switch_on, always_on, known_since, stats, unknown_reasons, orange_counts
            )

    overall = {
        "due": sum(v["due"] for v in stats.values()),
        "shown": sum(v["shown"] for v in stats.values()),
        "missing": sum(v["missing"] for v in stats.values()),
        "unknown": sum(v["unknown"] for v in stats.values()),
    }
    return {
        "active_agents": active_agents,
        "overall": overall,
        "per_agent": stats,
        "unknown_by_reason": dict(unknown_reasons),
        "excluded_orange_question": orange_counts["excluded"],
        "shown_with_orange_question": orange_counts["shown_with_orange"],
        "switch_on": switch_on,
        "always_on": sorted(always_on),
        "known_since": known_since.isoformat() if known_since else None,
    }


def format_missing_report(result: dict[str, Any]) -> str:
    ov = result["overall"]
    known_since = result["known_since"] or "unknown"
    state_label = "ON" if result["switch_on"] else "OFF"
    lines = [
        f"Switch: {state_label} (known since: {known_since}; always-on: {len(result['always_on'])})",
        f"Active agents: {len(result['active_agents'])}",
        f"Overall: due={ov['due']}, shown={ov['shown']}, missing={ov['missing']}, unknown={ov['unknown']}",
        f"Excluded (orange question #D9480F): {result['excluded_orange_question']}",
        "Unknown by reason:",
    ]
    if result["unknown_by_reason"]:
        for reason, cnt in sorted(result["unknown_by_reason"].items()):
            lines.append(f"  {reason}: {cnt}")
    else:
        lines.append("  none")

    lines.append("Per agent:")
    active_agents = result["active_agents"]
    for aid in sorted(active_agents.keys(), key=lambda k: (active_agents[k].lower(), k)):
        s = result["per_agent"][aid]
        lines.append(
            f"  {aid} ({active_agents[aid]}): due={s['due']}, shown={s['shown']}, missing={s['missing']}, unknown={s['unknown']}"
        )
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Read-only Next steps Stage 1 measurement tool."
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_picks = sub.add_parser("picks", help="Refresh pick-record.jsonl and print hit rates.")
    p_picks.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to openbot.db")
    p_picks.add_argument("--record", type=Path, default=DEFAULT_RECORD, help="Path to pick-record.jsonl")

    p_missing = sub.add_parser("missing", help="Print due, shown, missing, and unknown counts.")
    p_missing.add_argument("--db", type=Path, default=DEFAULT_DB, help="Path to openbot.db")
    p_missing.add_argument("--state-file", type=Path, default=DEFAULT_STATE, help="Path to Next steps state file")
    p_missing.add_argument("--always-on-file", type=Path, default=DEFAULT_ALWAYS_ON, help="Path to always-on file")
    p_missing.add_argument("--owner-id", default=None, help="Verified owner member ID (overrides owner-id file)")
    p_missing.add_argument("--owner-id-file", type=Path, default=DEFAULT_OWNER_ID_FILE, help="Path to one-line owner-id file")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "picks":
            summary = run_picks(args.db, args.record)
            print(format_picks_report(summary))
            return 0
        if args.command == "missing":
            result = run_missing(
                args.db,
                args.state_file,
                args.always_on_file,
                owner_id=args.owner_id,
                owner_id_file=args.owner_id_file,
            )
            print(format_missing_report(result))
            return 0
    except ValueError as exc:
        print(f"Configuration error: {exc}", file=sys.stderr)
        return 2
    except sqlite3.Error as exc:
        print(f"Database error: {type(exc).__name__}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"File error: {type(exc).__name__}", file=sys.stderr)
        return 1
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
