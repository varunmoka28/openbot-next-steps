from contextlib import ExitStack
from datetime import datetime, timezone
import io
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "next-steps/scripts"))
import rank


class Ranking(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        ledger = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "cards.sqlite3"
        self.db = sqlite3.connect(ledger)
        stack.callback(self.db.close)
        self.db.execute("CREATE TABLE cards(id TEXT PRIMARY KEY, month TEXT, tokens INTEGER)")
        stack.enter_context(patch.object(rank, "LEDGER", ledger))
        stack.enter_context(patch.dict(os.environ, TYPESAFE_API_KEY="offline"))
        clock = stack.enter_context(patch.object(rank, "datetime"))
        clock.now.return_value = datetime(2026, 12, 15, tzinfo=timezone.utc)
        self.http = stack.enter_context(patch("urllib.request.urlopen"))

    def run_card(self, mode="--ranked-card", **changes):
        data = dict(recipient="owner", purpose="suggestions", card="none",
                    question="Local only?", card_id="local-id", safe_to_share=True,
                    steps=["One", "Two", "Three", "Four"])
        data.update(changes)
        if mode == "--drafts":
            del data["question"]
        with patch.object(sys, "argv", ["rank.py"] + ([mode] if mode else [])), \
                patch.object(sys, "stdin", io.StringIO(json.dumps(data))), \
                patch.object(sys, "stdout", io.StringIO()) as out:
            rank.main()
        return json.loads(out.getvalue())

    def test_scored_once_and_settled(self):
        answers = {f"s{i}": {"score": n} for i, n in enumerate([0, 3, 1, 2], 1)}
        reply = {"answers": answers, "usage": {"input_tokens": 400}}
        self.http.return_value = io.StringIO(json.dumps(reply))
        result = self.run_card()
        self.assertEqual(result["steps"], ["Two", "Four", "Three"])
        self.assertEqual(result["scores"], [100, 67, 33])
        options = result["picker"]["questions"][0]["options"]
        self.assertEqual(options[0]["label"], "Two (Jev 100/100)")
        self.assertEqual(options[-1]["label"], "Dismiss")
        self.assertFalse(self.run_card()["scored"])
        self.http.assert_called_once()
        body = self.http.call_args.args[0].data
        self.assertNotIn(b"local-id", body)
        self.assertNotIn(b"Local only?", body)
        self.assertEqual(self.db.execute("SELECT tokens FROM cards").fetchall(), [(400,)])

    def test_only_shareable_owner_suggestions_can_spend(self):
        for changes in ({"safe_to_share": False}, {"card_id": ""}, {"card_id": None},
                        {"mode": "", "purpose": "input"}, {"mode": "--direct", "purpose": "input"}):
            self.assertFalse(self.run_card(**changes)["scored"])
        self.run_card(mode="--drafts")
        self.assertEqual(self.run_card(card="protected"), {"show": False})
        self.assertEqual(self.run_card(recipient="other"), {"show": False})
        with patch.dict(os.environ, TYPESAFE_API_KEY=""):
            self.assertFalse(self.run_card()["scored"])
        self.http.assert_not_called()
        self.assertEqual(self.db.execute("SELECT COUNT(*) FROM cards").fetchone(), (0,))

    def test_missing_ledger_does_not_reset_budget(self):
        with patch.object(rank, "LEDGER", rank.LEDGER.with_name("missing")):
            self.assertFalse(self.run_card()["scored"])
            self.assertFalse(rank.LEDGER.exists())
        self.http.assert_not_called()

    def test_timeout_keeps_reservation_and_blocks_overspend(self):
        self.http.side_effect = TimeoutError()
        with patch.object(rank, "MONTHLY_TOKENS", rank.MAX_REQUEST_TOKENS):
            self.assertFalse(self.run_card()["scored"])
            self.assertFalse(self.run_card(card_id="second")["scored"])
        self.http.assert_called_once()
        self.assertEqual(self.db.execute("SELECT tokens FROM cards").fetchone(), (rank.MAX_REQUEST_TOKENS,))
