import unittest
from datetime import datetime, timedelta, timezone

from welcome_roles_bot.bot import (
    account_age_days,
    format_welcome,
    join_event_key,
    reaction_event_key,
)


class BotHelperTests(unittest.TestCase):
    def test_welcome_placeholders_are_replaced(self):
        self.assertEqual(
            format_welcome("Bienvenue {member} ({user}) sur {guild}", "Alice", "@Alice", "Serveur"),
            "Bienvenue @Alice (Alice) sur Serveur",
        )

    def test_account_age_uses_complete_days(self):
        now = datetime(2026, 1, 8, tzinfo=timezone.utc)
        created = now - timedelta(days=7, hours=2)
        self.assertEqual(account_age_days(created, now), 7)

    def test_account_age_is_never_negative(self):
        now = datetime(2026, 1, 8, tzinfo=timezone.utc)
        self.assertEqual(account_age_days(now + timedelta(days=1), now), 0)

    def test_reaction_event_key_contains_event_data(self):
        self.assertEqual(reaction_event_key(1, 2, "🎮"), "reaction:1:2:🎮")

    def test_join_event_key_changes_with_join_date(self):
        first = datetime(2026, 1, 1, tzinfo=timezone.utc)
        second = datetime(2026, 2, 1, tzinfo=timezone.utc)
        self.assertNotEqual(join_event_key(1, 2, first), join_event_key(1, 2, second))


if __name__ == "__main__":
    unittest.main()
