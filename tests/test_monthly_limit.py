from contextlib import ExitStack
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "next-steps/scripts"))
import rank


class MonthlyLimit(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        ledger = Path(stack.enter_context(tempfile.TemporaryDirectory())) / "card-budget.sqlite3"
        self.db = sqlite3.connect(ledger)
        stack.callback(self.db.close)
        with self.db:
            self.db.execute("CREATE TABLE cards(id TEXT PRIMARY KEY, month TEXT, tokens INTEGER)")
            self.db.executemany("INSERT INTO cards VALUES (?, '2026-12', 65536)", [(str(i),) for i in range(19)])
        self.policy = ledger.with_name("uncapped-rankers.txt")
        self.script = str(Path(rank.__file__).absolute())
        stack.enter_context(patch.object(rank, "LEDGER", ledger))
        self.clock = stack.enter_context(patch.object(rank, "datetime"))
        self.clock.now.return_value = datetime(2026, 12, 30, tzinfo=timezone.utc)

    def approve(self, script):
        self.policy.write_text(script + "\n", encoding="utf-8")
        self.policy.chmod(0o600)

    def test_only_exact_approved_path_can_exceed_limit(self):
        with self.assertRaisesRegex(ValueError, "Monthly budget"):
            rank.reserve_card("new")
        self.approve(self.script + ".other")
        with self.assertRaisesRegex(ValueError, "Monthly budget"):
            rank.reserve_card("new")
        self.approve(self.script)
        rank.reserve_card("new")
        rank.settle_card("new", 732)
        with self.assertRaises(sqlite3.IntegrityError):
            rank.reserve_card("new")
        row = self.db.execute("SELECT month, tokens FROM cards WHERE id='new'").fetchone()
        self.assertEqual(row, ("2026-12", 732))

    def test_only_uncapped_installation_can_cross_month_boundary(self):
        self.clock.now.return_value = datetime(2026, 12, 31, 23, 59, tzinfo=timezone.utc)
        with self.assertRaisesRegex(ValueError, "Month rollover"):
            rank.reserve_card("midnight")
        self.approve(self.script)
        rank.reserve_card("midnight")
        self.clock.now.return_value = datetime(2027, 1, 1, tzinfo=timezone.utc)
        with self.assertRaises(sqlite3.IntegrityError):
            rank.reserve_card("midnight")

    def test_unsafe_policy_cannot_grant_an_exception(self):
        self.approve(self.script)
        self.policy.chmod(0o644)
        with self.assertRaisesRegex(ValueError, "Unsafe ranking policy"):
            rank.reserve_card("untrusted")
        self.policy.chmod(0o600)
        real = self.policy.rename(self.policy.with_suffix(".other"))
        self.policy.symlink_to(real)
        with self.assertRaises(OSError):
            rank.reserve_card("symlink")
