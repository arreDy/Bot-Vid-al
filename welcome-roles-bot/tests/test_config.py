import json
import tempfile
import unittest
from pathlib import Path

from welcome_roles_bot.config import ConfigError, ConfigStore, validate_config


class ConfigStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.path = Path(self.temporary_directory.name) / "roles.json"
        self.store = ConfigStore(self.path)

    def tearDown(self):
        self.temporary_directory.cleanup()

    def test_default_configuration_has_no_roles(self):
        config = self.store.load()
        self.assertEqual(config["roles"], [])
        self.assertIsNone(config["welcome_channel_id"])

    def test_welcome_message_is_updated(self):
        self.store.set_welcome_message("Salut {user} !")
        config = self.store.load()
        self.assertEqual(config["welcome_message"], "Salut {user} !")

    def test_welcome_channel_is_updated(self):
        self.store.set_welcome_channel("123456789012345678")
        self.assertEqual(self.store.load()["welcome_channel_id"], "123456789012345678")

    def test_role_rules_can_be_added_and_removed(self):
        self.store.add_role_rule(
            "123456789012345678",
            "Joueur",
            {"type": "automatic", "account_age_days_min": 7},
        )
        self.store.add_role_rule(
            "123456789012345678",
            "Joueur",
            {"type": "reaction", "message_id": "234567890123456789", "emoji": "🎮"},
        )
        config = self.store.load()
        self.assertEqual(len(config["roles"]), 1)
        self.assertEqual(len(config["roles"][0]["rules"]), 2)
        self.store.remove_role("123456789012345678")
        self.assertEqual(self.store.load()["roles"], [])

    def test_duplicate_rule_is_not_added_twice(self):
        rule = {"type": "automatic", "account_age_days_min": 7}
        self.store.add_role_rule("123456789012345678", "Joueur", rule)
        self.store.add_role_rule("123456789012345678", "Joueur", rule)
        self.assertEqual(len(self.store.load()["roles"][0]["rules"]), 1)

    def test_adding_rule_without_name_preserves_role_name(self):
        self.store.add_role_rule(
            "123456789012345678",
            "Joueur",
            {"type": "automatic", "account_age_days_min": 7},
        )
        self.store.add_role_rule(
            "123456789012345678",
            None,
            {"type": "reaction", "message_id": "234567890123456789", "emoji": "🎮"},
        )
        self.assertEqual(self.store.load()["roles"][0]["name"], "Joueur")

    def test_invalid_role_id_is_rejected(self):
        with self.assertRaises(ConfigError):
            self.store.add_role_rule("abc", "Joueur", {"type": "automatic", "account_age_days_min": 7})

    def test_negative_automatic_age_is_rejected(self):
        config = {
            "welcome_message": "Bonjour",
            "welcome_channel_id": None,
            "roles": [
                {
                    "role_id": "123456789012345678",
                    "name": "Joueur",
                    "rules": [{"type": "automatic", "account_age_days_min": -1}],
                }
            ],
        }
        with self.assertRaises(ConfigError):
            validate_config(config)

    def test_unknown_rule_type_is_rejected(self):
        config = {
            "welcome_message": "Bonjour",
            "welcome_channel_id": None,
            "roles": [
                {
                    "role_id": "123456789012345678",
                    "name": "Joueur",
                    "rules": [{"type": "unknown"}],
                }
            ],
        }
        with self.assertRaises(ConfigError):
            validate_config(config)

    def test_invalid_json_is_reported(self):
        self.path.write_text("{invalid", encoding="utf-8")
        with self.assertRaises(ConfigError):
            self.store.load()

    def test_saved_file_is_valid_json(self):
        self.store.set_welcome_message("Bonjour {member}")
        data = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(data["welcome_message"], "Bonjour {member}")


if __name__ == "__main__":
    unittest.main()
