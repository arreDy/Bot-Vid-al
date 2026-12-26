import tempfile
import unittest
from pathlib import Path

from welcome_roles_bot.storage import SQLiteStore


class SQLiteStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.store = SQLiteStore(Path(self.temporary_directory.name) / "bot.sqlite")

    def tearDown(self):
        self.store.close()
        self.temporary_directory.cleanup()

    def test_event_is_only_marked_once(self):
        self.assertTrue(self.store.mark_event("join:1"))
        self.assertFalse(self.store.mark_event("join:1"))

    def test_forgotten_event_can_be_marked_again(self):
        self.store.mark_event("reaction:1")
        self.store.forget_event("reaction:1")
        self.assertTrue(self.store.mark_event("reaction:1"))

    def test_answers_are_saved_and_updated(self):
        self.store.save_answer("1", "2", "question", "oui")
        self.assertEqual(self.store.get_answers("1", "2"), {"question": "oui"})
        self.store.save_answer("1", "2", "question", "non")
        self.assertEqual(self.store.get_answers("1", "2"), {"question": "non"})

    def test_answers_are_isolated_by_member(self):
        self.store.save_answer("1", "2", "question", "oui")
        self.assertEqual(self.store.get_answers("1", "3"), {})

    def test_answers_can_be_cleared(self):
        self.store.save_answer("1", "2", "question", "oui")
        self.store.clear_answers("1", "2")
        self.assertEqual(self.store.get_answers("1", "2"), {})


if __name__ == "__main__":
    unittest.main()
