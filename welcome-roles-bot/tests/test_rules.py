import unittest

from welcome_roles_bot.rules import (
    has_questionnaire,
    questionnaire_questions,
    roles_for_answers,
    roles_for_automatic,
    roles_for_reaction,
)


CONFIG = {
    "welcome_message": "Bienvenue {member}",
    "welcome_channel_id": None,
    "roles": [
        {
            "role_id": "111111111111111111",
            "name": "Joueur",
            "rules": [
                {"type": "reaction", "message_id": "222222222222222222", "emoji": "🎮"},
                {"type": "questionnaire", "question": "Joues-tu ?", "answer": "Oui"},
                {"type": "automatic", "account_age_days_min": 7},
            ],
        },
        {
            "role_id": "333333333333333333",
            "name": "Passionné",
            "rules": [
                {"type": "questionnaire", "question": "Joues-tu ?", "answer": "oui"},
            ],
        },
    ],
}


class RuleTests(unittest.TestCase):
    def test_matching_reaction_assigns_role(self):
        self.assertEqual(
            roles_for_reaction(CONFIG, "222222222222222222", "🎮"),
            ["111111111111111111"],
        )

    def test_wrong_reaction_does_not_assign_role(self):
        self.assertEqual(roles_for_reaction(CONFIG, "222222222222222222", "❌"), [])

    def test_wrong_message_does_not_assign_role(self):
        self.assertEqual(roles_for_reaction(CONFIG, "999999999999999999", "🎮"), [])

    def test_questionnaire_answers_ignore_case_and_spaces(self):
        self.assertEqual(
            roles_for_answers(CONFIG, {"  Joues-tu ?  ": "  OUI  "}),
            ["111111111111111111", "333333333333333333"],
        )

    def test_wrong_questionnaire_answer_does_not_assign_role(self):
        self.assertEqual(roles_for_answers(CONFIG, {"Joues-tu ?": "non"}), [])

    def test_automatic_rule_uses_age_threshold(self):
        self.assertEqual(roles_for_automatic(CONFIG, 6), [])
        self.assertEqual(roles_for_automatic(CONFIG, 7), ["111111111111111111"])

    def test_questionnaire_questions_are_unique(self):
        self.assertEqual(questionnaire_questions(CONFIG), ["Joues-tu ?"])

    def test_questionnaire_detection(self):
        self.assertTrue(has_questionnaire(CONFIG))
        self.assertFalse(has_questionnaire({"roles": []}))


if __name__ == "__main__":
    unittest.main()
