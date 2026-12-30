"""Offline checks for the switch and the monthly limit. No Jev calls."""
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import subprocess
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1] / "next-steps"
sys.path.insert(0, str(ROOT / "scripts"))
import rank


class Settings(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)
        ledger = self.dir / "card-budget.sqlite3"
        self.db = sqlite3.connect(ledger)
        self.addCleanup(self.db.close)
        with self.db:
            self.db.execute("CREATE TABLE cards(id TEXT PRIMARY KEY, month TEXT, tokens INTEGER)")
        for target, value in (("LEDGER", ledger), ("RECEIPTS", self.dir / "receipts")):
            patcher = patch.object(rank, target, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        clock = patch.object(rank, "datetime")
        clock.start().now.return_value = datetime(2026, 12, 15, tzinfo=timezone.utc)
        self.addCleanup(clock.stop)
        http = patch("urllib.request.urlopen")
        self.http = http.start()
        self.addCleanup(http.stop)

    def card(self, card_id="c1", **extra):
        data = dict(recipient="owner", purpose="suggestions", card="none", card_id=card_id,
                    question="Next?", ranking_approved=False, safe_to_share=False,
                    steps=["One", "Two", "Three"], **extra)
        return rank.generate(data, ["--ranked-card"])

    def fill_month(self):
        with self.db:
            self.db.executemany("INSERT INTO cards VALUES (?, '2026-12', 65536)",
                                [(str(i),) for i in range(18)])

    def test_missing_state_keeps_cards_on(self):
        self.assertIn("picker", self.card())

    def test_off_hides_cards_except_listed_agents(self):
        for value in (b"OFF\n", b"garbled"):
            (self.dir / "state").write_bytes(value)
            self.assertEqual(self.card(agent_id="agent-a"), {"show": False, "why": "Next steps is off"})
        (self.dir / "always-on").write_text("agent-a\n")
        self.assertIn("picker", self.card(agent_id="agent-a"))
        self.assertFalse(self.card("c2", agent_id="agent-b")["show"])
        self.http.assert_not_called()

    def test_off_does_not_block_required_questions(self):
        (self.dir / "state").write_bytes(b"OFF\n")
        result = rank.generate(dict(recipient="owner", purpose="input", question="Which?",
                                    steps=["A", "B"]), ["--direct"])
        self.assertIn("picker", result)

    def test_limit_applies_unless_exact_path_is_listed_privately(self):
        self.fill_month()
        with self.assertRaisesRegex(ValueError, "Monthly budget"):
            rank.reserve_card("new")
        policy = self.dir / "uncapped-rankers.txt"
        policy.mkdir(mode=0o700)
        with self.assertRaisesRegex(ValueError, "Unsafe ranking policy"):
            rank.reserve_card("new")
        policy.rmdir()
        script = str(Path(rank.__file__).absolute())
        policy.write_text(script + ".other\n")
        policy.chmod(0o600)
        with self.assertRaisesRegex(ValueError, "Monthly budget"):
            rank.reserve_card("new")
        policy.write_text(script + "\n")
        policy.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "Unsafe ranking policy"):
            rank.reserve_card("new")
        policy.chmod(0o600)
        rank.reserve_card("new")
        with self.assertRaises(sqlite3.IntegrityError):
            rank.reserve_card("new")

    def test_switch_script(self):
        script = shutil.copy(ROOT / "switch.py", self.dir)
        run = lambda arg: subprocess.run([sys.executable, "-I", script, arg],
                                         capture_output=True, text=True).stdout.strip()
        self.assertEqual([run("status"), run("off"), run("status"), run("on")], ["ON", "OFF", "OFF", "ON"])


if __name__ == "__main__":
    unittest.main()
