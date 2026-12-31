"""Offline unit tests for next-steps/scripts/measure.py. Standard library only."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sqlite3
import stat
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1] / "next-steps"
sys.path.insert(0, str(ROOT / "scripts"))
import measure

OWNER_ID = "00000000-0000-0000-0000-000000000001"
SECRET_STEP = "PRIVATE_STEP_TEXT_9f8e7d"
SECRET_QUESTION = "PRIVATE_QUESTION_TEXT_6c5b4a"
SECRET_MESSAGE = "PRIVATE_MESSAGE_TEXT_3a2b1c"
SECRET_TYPED = "PRIVATE_TYPED_ANSWER_0xdeadbeef"


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def _make_schema(conn: sqlite3.Connection) -> None:
    conn.executescript(
        """
        CREATE TABLE projection_agents (
            agent_id TEXT PRIMARY KEY,
            thread_id TEXT,
            model TEXT NOT NULL,
            updated_at TEXT,
            sort_order INTEGER NOT NULL,
            agent_json TEXT NOT NULL,
            last_event_sequence INTEGER NOT NULL
        );
        CREATE TABLE projection_threads (
            thread_id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL,
            title TEXT NOT NULL,
            active_turn_id TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            last_event_sequence INTEGER NOT NULL
        );
        CREATE TABLE projection_agent_threads (
            thread_id TEXT PRIMARY KEY,
            agent_id TEXT NOT NULL,
            legacy_task_id TEXT UNIQUE,
            origin TEXT NOT NULL,
            title TEXT NOT NULL,
            title_source TEXT NOT NULL,
            outcome TEXT,
            error TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            archived_at TEXT,
            last_event_sequence INTEGER NOT NULL,
            branch_source_thread_id TEXT,
            branch_source_message_id TEXT,
            branch_through_message_id TEXT,
            routine_id TEXT,
            workflow_id TEXT
        );
        CREATE TABLE projection_turns (
            turn_id TEXT PRIMARY KEY,
            thread_id TEXT NOT NULL,
            provider_session_id TEXT,
            status TEXT NOT NULL,
            started_at TEXT NOT NULL,
            completed_at TEXT,
            last_event_sequence INTEGER NOT NULL
        );
        CREATE TABLE projection_thread_messages (
            thread_id TEXT NOT NULL,
            message_id TEXT NOT NULL,
            turn_id TEXT,
            author TEXT NOT NULL,
            status TEXT NOT NULL,
            item_type TEXT,
            created_at TEXT NOT NULL,
            ordinal INTEGER NOT NULL,
            message_json TEXT NOT NULL,
            last_event_sequence INTEGER NOT NULL,
            PRIMARY KEY(thread_id, message_id)
        );
        CREATE TABLE projection_mailbox_messages (
            message_id TEXT PRIMARY KEY,
            sender_kind TEXT NOT NULL,
            sender_agent_id TEXT,
            text TEXT NOT NULL,
            reply_to_message_id TEXT,
            created_at TEXT NOT NULL,
            message_json TEXT NOT NULL,
            last_event_sequence INTEGER NOT NULL
        );
        CREATE TABLE projection_deliveries (
            delivery_id TEXT PRIMARY KEY,
            message_id TEXT NOT NULL,
            recipient_agent_id TEXT NOT NULL,
            status TEXT NOT NULL,
            turn_id TEXT,
            error TEXT,
            created_at TEXT NOT NULL,
            delivery_json TEXT NOT NULL,
            last_event_sequence INTEGER NOT NULL
        );
        CREATE TABLE projection_channel_messages (
            channel_id TEXT NOT NULL,
            message_id TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            message_json TEXT NOT NULL,
            PRIMARY KEY(channel_id, message_id)
        );
        CREATE TABLE projection_channel_tasks (
            task_id TEXT PRIMARY KEY,
            channel_id TEXT NOT NULL,
            task_json TEXT NOT NULL
        );
        """
    )


def _optional_qp(
    scores: list[int] | None,
    resolution: dict | None,
    qid: str = "next-steps",
) -> dict:
    if scores is not None:
        opts = [{"label": f"{SECRET_STEP} {i + 1} (Jev {sc}/100)"} for i, sc in enumerate(scores)]
    else:
        opts = [{"label": f"{SECRET_STEP} {i + 1} (unscored)"} for i in range(3)]
    opts.append({"label": "Dismiss"})
    return {
        "questions": [
            {
                "id": qid,
                "header": "Next steps",
                "question": SECRET_QUESTION,
                "options": opts,
            }
        ],
        "resolution": resolution,
    }


def _direct_qp(resolution: dict | None = None) -> dict:
    return {
        "questions": [
            {
                "id": "next-steps",
                "header": "Next steps",
                "question": SECRET_QUESTION,
                "options": [{"label": "Yes"}, {"label": "No"}],
            }
        ],
        "resolution": resolution,
    }


class MeasureTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.dir = Path(self._tmp.name)
        self.db_path = self.dir / "openbot.db"
        self.record_path = self.dir / "pick-record.jsonl"
        self.state_path = self.dir / "state"
        self.always_on_path = self.dir / "always-on"
        self.owner_id_path = self.dir / "owner-id"

        self.base_time = datetime(2026, 12, 31, 10, 0, 0, tzinfo=timezone.utc)
        self.state_path.write_bytes(b"ON\n")
        self.always_on_path.write_text("agent-a\n", encoding="utf-8")
        self.owner_id_path.write_text(OWNER_ID + "\n", encoding="utf-8")
        os.chmod(self.owner_id_path, 0o600)
        # Set mtime of state/always-on to base_time so turns >= base_time are known
        ts_sec = self.base_time.timestamp()
        os.utime(self.state_path, (ts_sec, ts_sec))
        os.utime(self.always_on_path, (ts_sec, ts_sec))

        self.conn = sqlite3.connect(self.db_path)
        self.addCleanup(self.conn.close)
        _make_schema(self.conn)
        self._seed_agents()

    def _seed_agents(self) -> None:
        agents = [
            ("agent-a", "Alpha", False),
            ("agent-b", "Beta", False),
            ("agent-archived", "Archived", True),
        ]
        for idx, (aid, name, archived) in enumerate(agents):
            self.conn.execute(
                "INSERT INTO projection_agents VALUES (?, ?, 'gemini', ?, ?, ?, ?)",
                (
                    aid,
                    f"th-{aid}",
                    _iso(self.base_time),
                    idx,
                    json.dumps({"name": name, "archived": archived}),
                    idx + 1,
                ),
            )
            self.conn.execute(
                "INSERT INTO projection_threads VALUES (?, ?, ?, NULL, ?, ?, ?)",
                (f"th-{aid}", aid, f"Main {name}", _iso(self.base_time), _iso(self.base_time), idx + 1),
            )
        self.conn.commit()

    def _add_turn(
        self,
        turn_id: str,
        thread_id: str,
        ts: datetime,
        messages: list[tuple[str, str, str | None, dict]],
        status: str = "completed",
    ) -> None:
        self.conn.execute(
            "INSERT INTO projection_turns VALUES (?, ?, NULL, ?, ?, ?, 1)",
            (turn_id, thread_id, status, _iso(ts), _iso(ts + timedelta(seconds=5)) if status == "completed" else None),
        )
        for ordinal, (mid, author, item_type, payload) in enumerate(messages, start=1):
            t = _iso(ts + timedelta(seconds=ordinal))
            payload = dict(payload)
            payload.setdefault("createdAt", t)
            self.conn.execute(
                "INSERT INTO projection_thread_messages VALUES (?, ?, ?, ?, 'completed', ?, ?, ?, ?, 1)",
                (thread_id, mid, turn_id, author, item_type, t, ordinal, json.dumps(payload)),
            )
        self.conn.commit()

    def _user_msg(self, sender_id: str | None = OWNER_ID, source: str = "user") -> dict:
        d: dict = {"source": source, "text": SECRET_MESSAGE}
        if sender_id is not None:
            d["senderMember"] = {"id": sender_id}
        return d

    def test_read_only_connection_refuses_writes(self) -> None:
        """Must fail: writing through the script's own DB connection is refused."""
        with measure.connect_ro(self.db_path) as ro:
            with self.assertRaises(sqlite3.OperationalError):
                ro.execute(
                    "INSERT INTO projection_agents VALUES ('bad', NULL, 'm', NULL, 9, '{}', 1)"
                )

    def test_picks_outcomes_rerun_and_privacy(self) -> None:
        t0 = self.base_time + timedelta(minutes=1)
        # 1. picked_place_1 (best >= 50)
        qp1 = _optional_qp([80, 40, 20], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [f"{SECRET_STEP} 1 (Jev 80/100)"]}},
        })
        # 2. picked_place_2 (best < 50)
        qp2 = _optional_qp([45, 30, 10], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [f"{SECRET_STEP} 2 (Jev 30/100)"]}},
        })
        # 3. picked_place_3 (unscored)
        qp3 = _optional_qp(None, {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [f"{SECRET_STEP} 3 (unscored)"]}},
        })
        # 4. dismissed (best >= 50)
        qp4 = _optional_qp([70, 50, 20], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": ["Dismiss"]}},
        })
        # 5. typed (best < 50)
        qp5 = _optional_qp([40, 20, 10], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [SECRET_TYPED]}},
        })
        # 6. no_answer:cancelled
        qp6 = _optional_qp([60, 40, 20], {"status": "cancelled"})
        # 7. no_answer:expired
        qp7 = _optional_qp([60, 40, 20], {"status": "expired"})
        # 8. no_answer:skipped
        qp8 = _optional_qp([60, 40, 20], {
            "status": "answered",
            "responses": {"next-steps": {"status": "skipped", "answers": []}},
        })
        # 9. no_answer:pending (will be answered on rerun!)
        qp9 = _optional_qp([90, 50, 10], None)
        # 10. direct waiting question (must NOT appear in pick record)
        qp_direct = _direct_qp({"status": "answered", "responses": {"next-steps": {"status": "answered", "answers": ["Yes"]}}})

        all_qps = [
            ("c1", qp1), ("c2", qp2), ("c3", qp3), ("c4", qp4), ("c5", qp5),
            ("c6", qp6), ("c7", qp7), ("c8", qp8), ("c9", qp9), ("c_direct", qp_direct),
        ]
        for idx, (cid, qp) in enumerate(all_qps):
            self._add_turn(
                f"turn-{cid}",
                "th-agent-a",
                t0 + timedelta(minutes=idx),
                [
                    (f"u-{cid}", "user", None, self._user_msg()),
                    (f"a-{cid}", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
                    (cid, "assistant", "question_prompt", {"questionPrompt": qp}),
                ],
            )

        # First run: 9 optional cards (c_direct excluded), c9 is pending
        proc1 = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "picks",
             "--db", str(self.db_path), "--record", str(self.record_path)],
            capture_output=True, text=True, check=True,
        )
        self.assertEqual(stat.S_IMODE(self.record_path.stat().st_mode), 0o600)
        lines1 = [json.loads(l) for l in self.record_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(lines1), 9)
        by_id1 = {e["card_id"]: e for e in lines1}
        self.assertNotIn("c_direct", by_id1)
        self.assertEqual(by_id1["c1"]["outcome"], "picked_place_1")
        self.assertEqual(by_id1["c2"]["outcome"], "picked_place_2")
        self.assertEqual(by_id1["c3"]["outcome"], "picked_place_3")
        self.assertEqual(by_id1["c3"]["scored"], "unscored")
        self.assertEqual(by_id1["c3"]["scores"], [])
        self.assertEqual(by_id1["c4"]["outcome"], "dismissed")
        self.assertEqual(by_id1["c5"]["outcome"], "typed")
        self.assertEqual(by_id1["c6"]["outcome"], "no_answer:cancelled")
        self.assertEqual(by_id1["c7"]["outcome"], "no_answer:expired")
        self.assertEqual(by_id1["c8"]["outcome"], "no_answer:skipped")
        self.assertEqual(by_id1["c9"]["outcome"], "no_answer:pending")
        self.assertIn("Overall hit rate: 3/9 (33.3%)", proc1.stdout)
        self.assertIn("below 50: 1/2 (50.0%)", proc1.stdout)
        self.assertIn("50 or more: 1/6 (16.7%)", proc1.stdout)

        # Now answer c9 with place 1 and rerun: must update in place, no duplicate!
        qp9_answered = _optional_qp([90, 50, 10], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [f"{SECRET_STEP} 1 (Jev 90/100)"]}},
        })
        self.conn.execute(
            "UPDATE projection_thread_messages SET message_json = ? WHERE message_id = 'c9'",
            (json.dumps({"questionPrompt": qp9_answered, "createdAt": _iso(t0 + timedelta(minutes=8))}),),
        )
        self.conn.commit()

        proc2 = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "picks",
             "--db", str(self.db_path), "--record", str(self.record_path)],
            capture_output=True, text=True, check=True,
        )
        lines2 = [json.loads(l) for l in self.record_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(lines2), 9)
        by_id2 = {e["card_id"]: e for e in lines2}
        self.assertEqual(by_id2["c9"]["outcome"], "picked_place_1")
        self.assertIn("Overall hit rate: 4/9 (44.4%)", proc2.stdout)
        self.assertIn("50 or more: 2/6 (33.3%)", proc2.stdout)

        # Privacy check: none of the private texts appear in record or output
        record_text = self.record_path.read_text(encoding="utf-8")
        combined = record_text + "\n" + proc1.stdout + proc1.stderr + proc2.stdout + proc2.stderr
        for secret in (SECRET_STEP, SECRET_QUESTION, SECRET_MESSAGE, SECRET_TYPED):
            self.assertNotIn(secret, combined)

    def test_missing_classification_rules_and_switch(self) -> None:
        t0 = self.base_time + timedelta(minutes=1)

        # 1. Verified owner turn, no card -> due=1, missing=1 (agent-a)
        self._add_turn(
            "t-missing", "th-agent-a", t0,
            [
                ("u1", "user", None, self._user_msg()),
                ("a1", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 2. Bot turn (agent-exchange) -> excluded
        self._add_turn(
            "t-bot", "th-agent-a", t0 + timedelta(minutes=1),
            [
                ("b1", "agent", "agent-exchange", {"text": SECRET_MESSAGE}),
                ("b2", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 3. Routine turn (item_type='routine', even with source='user') -> excluded
        self._add_turn(
            "t-routine", "th-agent-a", t0 + timedelta(minutes=2),
            [
                ("r1", "user", "routine", {"source": "user", "text": SECRET_MESSAGE}),
                ("r2", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 4. Unknown sender (missing senderMember) -> unknown: missing_sender_member
        self._add_turn(
            "t-unknown-sender", "th-agent-a", t0 + timedelta(minutes=3),
            [
                ("us1", "user", None, self._user_msg(sender_id=None)),
                ("us2", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 5. Direct waiting question -> NOT due an optional card
        self._add_turn(
            "t-direct", "th-agent-a", t0 + timedelta(minutes=4),
            [
                ("d1", "user", None, self._user_msg()),
                ("d2", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
                ("d3", "assistant", "question_prompt", {"questionPrompt": _direct_qp()}),
            ],
        )

        # 6. Pick followed by follow-up answer with NO second card (same turn_id!) -> due=2, shown=1, missing=1
        qp_pick = _optional_qp([85, 60, 30], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [f"{SECRET_STEP} 1 (Jev 85/100)"]}},
        })
        self._add_turn(
            "t-pick-no-second", "th-agent-a", t0 + timedelta(minutes=5),
            [
                ("p1", "user", None, self._user_msg()),
                ("p2", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
                ("p3", "assistant", "question_prompt", {"questionPrompt": qp_pick}),
                ("p4", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 7. Dismiss followed by short reply with NO second card -> due=1, shown=1, missing=0
        qp_dismiss = _optional_qp([85, 60, 30], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": ["Dismiss"]}},
        })
        self._add_turn(
            "t-dismiss", "th-agent-a", t0 + timedelta(minutes=6),
            [
                ("dm1", "user", None, self._user_msg()),
                ("dm2", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
                ("dm3", "assistant", "question_prompt", {"questionPrompt": qp_dismiss}),
                ("dm4", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 8. Historical turn BEFORE state mtime -> unknown: unknown_past_switch_state
        self._add_turn(
            "t-old", "th-agent-a", self.base_time - timedelta(hours=2),
            [
                ("o1", "user", None, self._user_msg()),
                ("o2", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 9. Agent-b verified owner turn, no card
        self._add_turn(
            "t-b-missing", "th-agent-b", t0 + timedelta(minutes=7),
            [
                ("ub1", "user", None, self._user_msg()),
                ("ab1", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 10. Channel messages: bot, routine, unknown member, and verified owner root task
        ch_rows = [
            ("ch1", "m-bot", 1, {"author": {"kind": "member", "id": "agent:agent-a"}, "message": {"createdAt": _iso(t0)}}),
            ("ch1", "m-routine", 2, {"author": {"kind": "member", "id": "routine:r1"}, "message": {"createdAt": _iso(t0)}}),
            ("ch1", "m-unk", 3, {"author": {"kind": "member", "id": "mystery-id"}, "message": {"createdAt": _iso(t0)}}),
            ("ch1", "m-owner", 4, {"author": {"kind": "member", "id": OWNER_ID}, "message": {"createdAt": _iso(t0)}}),
            ("ch1", "channel-result-1", 5, {"author": {"kind": "agent", "id": "agent-b"}, "taskId": "ct-owner", "superseded": False, "message": {"createdAt": _iso(t0 + timedelta(seconds=10))}}),
        ]
        for cid, mid, seq, payload in ch_rows:
            self.conn.execute("INSERT INTO projection_channel_messages VALUES (?, ?, ?, ?)", (cid, mid, seq, json.dumps(payload)))

        ch_tasks = [
            ("ct-bot", "ch1", {"id": "ct-bot", "parentTaskId": None, "rootTaskId": "ct-bot", "ownerAgentId": "agent-b", "requestMessageId": "m-bot", "state": "completed"}),
            ("ct-routine", "ch1", {"id": "ct-routine", "parentTaskId": None, "rootTaskId": "ct-routine", "ownerAgentId": "agent-b", "requestMessageId": "m-routine", "state": "completed"}),
            ("ct-unk", "ch1", {"id": "ct-unk", "parentTaskId": None, "rootTaskId": "ct-unk", "ownerAgentId": "agent-b", "requestMessageId": "m-unk", "state": "completed"}),
            ("ct-owner", "ch1", {"id": "ct-owner", "parentTaskId": None, "rootTaskId": "ct-owner", "ownerAgentId": "agent-b", "requestMessageId": "m-owner", "state": "completed"}),
            ("ct-sub", "ch1", {"id": "ct-sub", "parentTaskId": "ct-owner", "rootTaskId": "ct-owner", "ownerAgentId": "agent-a", "requestMessageId": "m-owner", "state": "completed"}),
        ]
        for tid, cid, payload in ch_tasks:
            self.conn.execute("INSERT INTO projection_channel_tasks VALUES (?, ?, ?)", (tid, cid, json.dumps(payload)))
        self.conn.commit()

        # First check with switch ON:
        res_on = measure.run_missing(self.db_path, self.state_path, self.always_on_path, owner_id=OWNER_ID)
        self.assertEqual(res_on["per_agent"]["agent-a"], {"due": 4, "shown": 2, "missing": 2, "unknown": 2})
        self.assertEqual(res_on["per_agent"]["agent-b"], {"due": 2, "shown": 0, "missing": 2, "unknown": 1})
        self.assertEqual(res_on["overall"], {"due": 6, "shown": 2, "missing": 4, "unknown": 3})
        self.assertEqual(res_on["unknown_by_reason"], {
            "missing_sender_member": 1,
            "unknown_past_switch_state": 1,
            "unknown_channel_sender": 1,
        })

        # Now turn switch OFF with always-on containing only agent-a (same mtime = base_time)
        self.state_path.write_bytes(b"OFF\n")
        ts_sec = self.base_time.timestamp()
        os.utime(self.state_path, (ts_sec, ts_sec))

        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "missing",
             "--db", str(self.db_path),
             "--state-file", str(self.state_path),
             "--always-on-file", str(self.always_on_path),
             "--owner-id-file", str(self.owner_id_path)],
            capture_output=True, text=True, check=True,
        )
        # agent-a stays due (in always-on), agent-b has due=0 (switch OFF, not in always-on)
        self.assertIn("Overall: due=4, shown=2, missing=2, unknown=3", proc.stdout)
        self.assertIn("agent-a (Alpha): due=4, shown=2, missing=2, unknown=2", proc.stdout)
        self.assertIn("agent-b (Beta): due=0, shown=0, missing=0, unknown=1", proc.stdout)
        self.assertNotIn("agent-archived", proc.stdout)

        # Privacy check on missing output
        for secret in (SECRET_STEP, SECRET_QUESTION, SECRET_MESSAGE, SECRET_TYPED):
            self.assertNotIn(secret, proc.stdout + proc.stderr)

    def test_picks_deduplicates_channel_and_thread_and_collapses_old_record(self) -> None:
        """Fault 1: card in both tables counts once as surface='channel'; old duplicate record collapses."""
        t0 = self.base_time + timedelta(minutes=1)
        shared_id = "question-prompt:turn-dup:card-1"
        old_only_id = "question-prompt:turn-old:card-2"
        qp = _optional_qp([82, 40, 10], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [f"{SECRET_STEP} 1 (Jev 82/100)"]}},
        })

        # Same card_id in BOTH projection_thread_messages and projection_channel_messages
        self._add_turn(
            "turn-dup", "th-agent-a", t0,
            [
                ("u-dup", "user", None, self._user_msg()),
                (shared_id, "assistant", "question_prompt", {"questionPrompt": qp}),
            ],
        )
        self.conn.execute(
            "INSERT INTO projection_channel_messages VALUES (?, ?, ?, ?)",
            (
                "ch1",
                shared_id,
                1,
                json.dumps({
                    "author": {"kind": "agent", "id": "agent-a"},
                    "taskId": "ct-dup",
                    "superseded": False,
                    "message": {"createdAt": _iso(t0), "turnId": "turn-dup", "questionPrompt": qp},
                }),
            ),
        )
        self.conn.commit()

        # Pre-write an old-version record containing BOTH surface='channel' and surface='thread' entries
        old_entries = [
            {"time": _iso(t0), "agent_id": "agent-a", "surface": "channel", "card_id": shared_id, "scored": "jev", "scores": [82, 40, 10], "outcome": "no_answer:pending"},
            {"time": _iso(t0), "agent_id": "agent-a", "surface": "thread", "card_id": shared_id, "scored": "jev", "scores": [82, 40, 10], "outcome": "no_answer:pending"},
            {"time": _iso(t0), "agent_id": "agent-a", "surface": "channel", "card_id": old_only_id, "scored": "jev", "scores": [30, 20, 10], "outcome": "dismissed"},
            {"time": _iso(t0), "agent_id": "agent-a", "surface": "thread", "card_id": old_only_id, "scored": "jev", "scores": [30, 20, 10], "outcome": "dismissed"},
        ]
        self.record_path.write_text(
            "\n".join(json.dumps(e, sort_keys=True) for e in old_entries) + "\n",
            encoding="utf-8",
        )

        summary = measure.run_picks(self.db_path, self.record_path)
        self.assertEqual(summary["total"], 2)
        self.assertEqual(summary["picked"], 1)
        written = [json.loads(l) for l in self.record_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(written), 2)
        by_id = {e["card_id"]: e for e in written}
        self.assertEqual(by_id[shared_id]["surface"], "channel")
        self.assertEqual(by_id[shared_id]["outcome"], "picked_place_1")
        self.assertEqual(by_id[old_only_id]["surface"], "channel")

    def test_missing_excludes_channel_backing_turns(self) -> None:
        """Fault 2: channel-backing turns (root and subtask) do not leak into thread loop as unknown."""
        t0 = self.base_time + timedelta(minutes=1)
        # Channel root task + subtask
        self.conn.execute(
            "INSERT INTO projection_channel_tasks VALUES (?, ?, ?)",
            ("ct-root", "ch1", json.dumps({
                "id": "ct-root", "parentTaskId": None, "rootTaskId": "ct-root",
                "ownerAgentId": "agent-a", "requestMessageId": "m-owner", "state": "completed",
            })),
        )
        self.conn.execute(
            "INSERT INTO projection_channel_tasks VALUES (?, ?, ?)",
            ("ct-sub", "ch1", json.dumps({
                "id": "ct-sub", "parentTaskId": "ct-root", "rootTaskId": "ct-root",
                "ownerAgentId": "agent-b", "requestMessageId": "m-owner", "state": "completed",
            })),
        )
        self.conn.execute(
            "INSERT INTO projection_channel_messages VALUES (?, ?, ?, ?)",
            ("ch1", "m-owner", 1, json.dumps({"author": {"kind": "member", "id": OWNER_ID}, "message": {"createdAt": _iso(t0)}})),
        )
        self.conn.execute(
            "INSERT INTO projection_channel_messages VALUES (?, ?, ?, ?)",
            ("ch1", "turn-ch-root:assistant", 2, json.dumps({
                "author": {"kind": "agent", "id": "agent-a"}, "taskId": "ct-root", "superseded": False,
                "message": {"createdAt": _iso(t0 + timedelta(seconds=5)), "turnId": "turn-ch-root"},
            })),
        )
        self.conn.execute(
            "INSERT INTO projection_channel_messages VALUES (?, ?, ?, ?)",
            ("ch1", "turn-ch-sub:assistant", 3, json.dumps({
                "author": {"kind": "agent", "id": "agent-b"}, "taskId": "ct-sub", "superseded": False,
                "message": {"createdAt": _iso(t0 + timedelta(seconds=6)), "turnId": "turn-ch-sub"},
            })),
        )
        self.conn.commit()

        # Mirror both channel turns in projection_turns/projection_thread_messages without senderMember
        self._add_turn(
            "turn-ch-root", "th-agent-a", t0,
            [
                ("u-cr", "user", None, self._user_msg(sender_id=None)),
                ("a-cr", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )
        self._add_turn(
            "turn-ch-sub", "th-agent-b", t0 + timedelta(seconds=1),
            [
                ("u-cs", "user", None, self._user_msg(sender_id=None)),
                ("a-cs", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        res = measure.run_missing(self.db_path, self.state_path, self.always_on_path, owner_id=OWNER_ID)
        self.assertEqual(res["overall"], {"due": 1, "shown": 0, "missing": 1, "unknown": 0})
        self.assertEqual(res["unknown_by_reason"], {})
        self.assertEqual(res["per_agent"]["agent-a"], {"due": 1, "shown": 0, "missing": 1, "unknown": 0})
        self.assertEqual(res["per_agent"]["agent-b"], {"due": 0, "shown": 0, "missing": 0, "unknown": 0})

    def test_missing_agent_origin_thread_keeps_owner_excludes_bot(self) -> None:
        """Fault 3: in origin='agent' (no routine) threads, exclude bot turns but keep verified owner turns."""
        t0 = self.base_time + timedelta(minutes=1)
        self.conn.execute(
            "INSERT INTO projection_threads VALUES (?, ?, ?, NULL, ?, ?, 1)",
            ("th-bot-opened", "agent-a", "Bot opened thread", _iso(t0), _iso(t0)),
        )
        self.conn.execute(
            """
            INSERT INTO projection_agent_threads (
                thread_id, agent_id, legacy_task_id, origin, title, title_source,
                outcome, error, created_at, updated_at, archived_at, last_event_sequence,
                routine_id, workflow_id
            ) VALUES (?, ?, NULL, 'agent', 'Bot opened thread', 'agent', 'completed', NULL, ?, ?, NULL, 1, NULL, NULL)
            """,
            ("th-bot-opened", "agent-a", _iso(t0), _iso(t0)),
        )
        self.conn.commit()

        # Bot turn (no senderMember) in origin='agent' thread -> excluded, NOT unknown
        self._add_turn(
            "t-bot-in-agent-thread", "th-bot-opened", t0,
            [
                ("ubot", "user", None, self._user_msg(sender_id=None)),
                ("abot", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )
        # Verified owner turn in the same origin='agent' thread -> counted (due=1, missing=1)
        self._add_turn(
            "t-owner-in-agent-thread", "th-bot-opened", t0 + timedelta(minutes=1),
            [
                ("uowner", "user", None, self._user_msg(sender_id=OWNER_ID)),
                ("aowner", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        res = measure.run_missing(self.db_path, self.state_path, self.always_on_path, owner_id=OWNER_ID)
        self.assertEqual(res["overall"], {"due": 1, "shown": 0, "missing": 1, "unknown": 0})
        self.assertEqual(res["unknown_by_reason"], {})
        self.assertEqual(res["per_agent"]["agent-a"], {"due": 1, "shown": 0, "missing": 1, "unknown": 0})

    def test_missing_orange_question_and_answer_colours(self) -> None:
        """Orange #D9480F in visible answer excludes from due (thread, channel, after pick); #FFE066/#1C7ED6 still missing."""
        t0 = self.base_time + timedelta(minutes=1)

        # 1. Thread orange question (lowercase #d9480f) without card -> excluded (not due)
        self._add_turn(
            "t-orange-thread", "th-agent-a", t0,
            [
                ("u-ot", "user", None, self._user_msg()),
                ("a-ot", "assistant", "final_answer", {"text": r"$\textcolor{#d9480f}{\textsf{May I proceed?}}$ " + SECRET_QUESTION}),
            ],
        )

        # 2. Channel orange question (#D9480F) without card -> excluded (not due)
        self.conn.execute(
            "INSERT INTO projection_channel_tasks VALUES (?, ?, ?)",
            ("ct-orange", "ch1", json.dumps({
                "id": "ct-orange", "parentTaskId": None, "rootTaskId": "ct-orange",
                "ownerAgentId": "agent-a", "requestMessageId": "m-orange-req", "state": "completed",
            })),
        )
        self.conn.execute(
            "INSERT INTO projection_channel_messages VALUES (?, ?, ?, ?)",
            ("ch1", "m-orange-req", 1, json.dumps({"author": {"kind": "member", "id": OWNER_ID}, "message": {"createdAt": _iso(t0)}})),
        )
        self.conn.execute(
            "INSERT INTO projection_channel_messages VALUES (?, ?, ?, ?)",
            ("ch1", "channel-result-orange", 2, json.dumps({
                "author": {"kind": "agent", "id": "agent-a"}, "taskId": "ct-orange", "superseded": False,
                "message": {"createdAt": _iso(t0 + timedelta(seconds=5)), "text": r"$\textcolor{#D9480F}{\textsf{May I deploy?}}$ " + SECRET_QUESTION},
            })),
        )
        self.conn.commit()

        # 3. After a pick: segment 0 shown, segment 1 ends with orange question without second card -> excluded
        qp_pick = _optional_qp([80, 50, 20], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": [f"{SECRET_STEP} 1 (Jev 80/100)"]}},
        })
        self._add_turn(
            "t-orange-after-pick", "th-agent-a", t0 + timedelta(minutes=1),
            [
                ("u-op", "user", None, self._user_msg()),
                ("a-op1", "assistant", "agentMessage", {"text": SECRET_MESSAGE}),
                ("c-op", "assistant", "question_prompt", {"questionPrompt": qp_pick}),
                ("a-op2", "assistant", "agentMessage", {"text": r"$\textcolor{#D9480F}{\textsf{Confirm delete?}}$"}),
            ],
        )

        # 4. #D9480F only in owner's message and progress note (commentary), NOT in visible answer -> STILL missing
        self._add_turn(
            "t-orange-non-answer", "th-agent-a", t0 + timedelta(minutes=2),
            [
                ("u-ona", "user", None, {"source": "user", "senderMember": {"id": OWNER_ID}, "text": "#D9480F " + SECRET_MESSAGE}),
                ("cm-ona", "assistant", "commentary", {"text": "Checking #D9480F progress note"}),
                ("a-ona", "assistant", "final_answer", {"text": "Plain answer without orange."}),
            ],
        )

        # 5. Answer colour #FFE066 without card -> STILL missing
        self._add_turn(
            "t-yellow", "th-agent-b", t0 + timedelta(minutes=3),
            [
                ("u-y", "user", None, self._user_msg()),
                ("a-y", "assistant", "final_answer", {"text": r"$\textcolor{#FFE066}{\textsf{Done.}}$"}),
            ],
        )

        # 6. Answer colour #1C7ED6 without card -> STILL missing
        self._add_turn(
            "t-blue", "th-agent-b", t0 + timedelta(minutes=4),
            [
                ("u-bl", "user", None, self._user_msg()),
                ("a-bl", "assistant", "final_answer", {"text": r"$\textcolor{#1C7ED6}{\textsf{Done.}}$"}),
            ],
        )

        # 7. Orange question WITH an optional card -> stays counted as shown (not excluded)
        qp_shown = _optional_qp([70, 40, 20], {
            "status": "answered",
            "responses": {"next-steps": {"status": "answered", "answers": ["Dismiss"]}},
        })
        self._add_turn(
            "t-orange-with-card", "th-agent-a", t0 + timedelta(minutes=5),
            [
                ("u-owc", "user", None, self._user_msg()),
                ("a-owc", "assistant", "final_answer", {"text": r"$\textcolor{#D9480F}{\textsf{May I continue?}}$"}),
                ("c-owc", "assistant", "question_prompt", {"questionPrompt": qp_shown}),
            ],
        )

        res = measure.run_missing(self.db_path, self.state_path, self.always_on_path, owner_id=OWNER_ID)
        self.assertEqual(res["excluded_orange_question"], 3)
        self.assertEqual(res["shown_with_orange_question"], 1)
        # agent-a: t-orange-after-pick seg0 (shown) + t-orange-non-answer (missing) + t-orange-with-card (shown) => due=3, shown=2, missing=1
        self.assertEqual(res["per_agent"]["agent-a"], {"due": 3, "shown": 2, "missing": 1, "unknown": 0})
        # agent-b: t-yellow (missing) + t-blue (missing) => due=2, shown=0, missing=2
        self.assertEqual(res["per_agent"]["agent-b"], {"due": 2, "shown": 0, "missing": 2, "unknown": 0})
        self.assertEqual(res["overall"], {"due": 5, "shown": 2, "missing": 3, "unknown": 0})

        proc = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "missing",
             "--db", str(self.db_path),
             "--state-file", str(self.state_path),
             "--always-on-file", str(self.always_on_path),
             "--owner-id-file", str(self.owner_id_path)],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("\nExcluded (orange question #D9480F): 3\n", proc.stdout)
        for secret in (SECRET_STEP, SECRET_QUESTION, SECRET_MESSAGE, SECRET_TYPED):
            self.assertNotIn(secret, proc.stdout + proc.stderr)

    def test_owner_id_resolution_argument_file_and_missing(self) -> None:
        """--owner-id beats owner-id file; file used when arg omitted; missing/empty fails non-zero with no file written."""
        t0 = self.base_time + timedelta(minutes=1)
        self._add_turn(
            "t-owner-cfg", "th-agent-a", t0,
            [
                ("u-cfg", "user", None, self._user_msg(sender_id=OWNER_ID)),
                ("a-cfg", "assistant", "final_answer", {"text": SECRET_MESSAGE}),
            ],
        )

        # 1. File used when --owner-id is omitted
        proc_file = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "missing",
             "--db", str(self.db_path),
             "--state-file", str(self.state_path),
             "--always-on-file", str(self.always_on_path),
             "--owner-id-file", str(self.owner_id_path)],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("Overall: due=1, shown=0, missing=1, unknown=0", proc_file.stdout)

        # 2. --owner-id argument beats owner-id file
        other_file = self.dir / "other-owner-id"
        other_file.write_text("00000000-0000-0000-0000-000000009999\n", encoding="utf-8")
        proc_arg = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "missing",
             "--db", str(self.db_path),
             "--state-file", str(self.state_path),
             "--always-on-file", str(self.always_on_path),
             "--owner-id-file", str(other_file),
             "--owner-id", OWNER_ID],
            capture_output=True, text=True, check=True,
        )
        self.assertIn("Overall: due=1, shown=0, missing=1, unknown=0", proc_arg.stdout)

        # 3. Both missing -> non-zero exit, clear message, nothing written
        missing_file = self.dir / "does-not-exist-owner-id"
        proc_missing = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "missing",
             "--db", str(self.db_path),
             "--state-file", str(self.state_path),
             "--always-on-file", str(self.always_on_path),
             "--owner-id-file", str(missing_file)],
            capture_output=True, text=True,
        )
        self.assertNotEqual(proc_missing.returncode, 0)
        self.assertIn("Owner ID is required", proc_missing.stderr)
        self.assertFalse(missing_file.exists())
        self.assertFalse(self.record_path.exists())

        # 4. Empty owner-id file -> non-zero exit, clear message, nothing written
        empty_file = self.dir / "empty-owner-id"
        empty_file.write_text("   \n", encoding="utf-8")
        proc_empty = subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "measure.py"), "missing",
             "--db", str(self.db_path),
             "--state-file", str(self.state_path),
             "--always-on-file", str(self.always_on_path),
             "--owner-id-file", str(empty_file)],
            capture_output=True, text=True,
        )
        self.assertNotEqual(proc_empty.returncode, 0)
        self.assertIn("Owner ID is required", proc_empty.stderr)
        self.assertFalse(self.record_path.exists())

    def test_default_paths_linux_and_macos(self) -> None:
        """Default DB and shared next-steps folder follow Linux and macOS conventions."""
        fake_home = Path("/Users/example")
        linux_db, linux_dir = measure.default_paths("linux", fake_home)
        self.assertEqual(linux_db, Path("/var/lib/openbot/.config/OpenBot/openbot.db"))
        self.assertEqual(linux_dir, Path("/var/lib/openbot/OpenBot/Shared/tools/next-steps"))

        mac_db, mac_dir = measure.default_paths("darwin", fake_home)
        self.assertEqual(mac_db, Path("/Users/example/Library/Application Support/OpenBot/openbot.db"))
        self.assertEqual(mac_dir, Path("/Users/example/OpenBot/Shared/tools/next-steps"))


if __name__ == "__main__":
    unittest.main()
