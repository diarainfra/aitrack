"""UI-s kustutatud tund ei tohi prompt-eventide põhjal pärast salvestamist tagasi ilmuda."""
import tempfile
import unittest
from pathlib import Path

import aitrack as A

DATE = "2026-12-23"
CFG = {"timezone": "UTC"}   # serveri vöönd erineb kasutaja omast (+2)


def item(hour, utc, text="Tegin tööd"):
    return {"hour": hour, "key": f"k:{DATE}T{utc}:00:00+00:00|__hour__", "objekt": text,
            "saavutus": text, "takistus": "", "teadmine": "", "tool": "Claude"}


class DeletedHourTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "server.db"
        self.tok = A._db_add_user(self.db, "ivar")
        with A._db_connect(self.db) as conn:
            uid = conn.execute("SELECT id FROM users").fetchone()["id"]
            for i, utc in enumerate(("19", "20")):
                ts = f"{DATE}T{utc}:10:00+00:00"
                conn.execute("INSERT INTO prompt_events(user_id, event_key, tool, project, prompt_text, started_at, "
                             "ended_at, duration_seconds, created_at) VALUES (?, ?, 'Claude', 'palm', '', ?, ?, 0, ?)",
                             (uid, f"e{i}", ts, ts, ts))
        self.first, self.second = item("21:00–22:00", "19"), item("22:00–23:00", "20")
        self.save([self.first, self.second], shown=[])

    def save(self, rows, shown):
        A._db_replace_day_rows(self.db, self.tok, DATE, rows, {"shown": shown})

    def hours(self):
        return [r[1] for r in A._db_rows_for_day(self.db, self.tok, DATE, CFG)]

    def test_deleted_hour_stays_deleted(self):
        self.save([self.first], shown=[self.first, self.second])
        self.assertEqual(self.hours(), ["21:00–22:00"])
        self.save([self.first], shown=[self.first])       # järgmine salvestus ei too tagasi
        self.assertEqual(self.hours(), ["21:00–22:00"])

    def test_all_hours_deleted(self):
        self.save([], shown=[self.first, self.second])
        self.assertEqual(self.hours(), [])

    def test_hour_not_shown_in_ui_is_not_treated_as_deleted(self):
        self.save([self.first], shown=[self.first])
        self.assertEqual(self.hours(), ["21:00–22:00", "22:00–23:00"])

    def test_readded_hour_is_visible_again(self):
        self.save([self.first], shown=[self.first, self.second])
        self.save([self.first, self.second], shown=[self.first])
        self.assertEqual(self.hours(), ["21:00–22:00", "22:00–23:00"])


if __name__ == "__main__":
    unittest.main()
