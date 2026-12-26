from __future__ import annotations

from typing import Any


def normalize_text(value: str) -> str:
    return " ".join(value.casefold().split())


def _add_role(role_ids: list[str], role_id: str) -> None:
    if role_id not in role_ids:
        role_ids.append(role_id)


def roles_for_reaction(config: dict[str, Any], message_id: str, emoji: str) -> list[str]:
    role_ids: list[str] = []
    for role in config["roles"]:
        for rule in role["rules"]:
            if rule["type"] == "reaction" and rule["message_id"] == message_id and rule["emoji"] == emoji:
                _add_role(role_ids, role["role_id"])
    return role_ids


def roles_for_answers(config: dict[str, Any], answers: dict[str, str]) -> list[str]:
    normalized_answers = {normalize_text(question): normalize_text(answer) for question, answer in answers.items()}
    role_ids: list[str] = []
    for role in config["roles"]:
        for rule in role["rules"]:
            if rule["type"] != "questionnaire":
                continue
            question = normalize_text(rule["question"])
            if question in normalized_answers and normalized_answers[question] == normalize_text(rule["answer"]):
                _add_role(role_ids, role["role_id"])
    return role_ids


def roles_for_automatic(config: dict[str, Any], account_age_days: int) -> list[str]:
    role_ids: list[str] = []
    for role in config["roles"]:
        for rule in role["rules"]:
            if rule["type"] == "automatic" and account_age_days >= rule["account_age_days_min"]:
                _add_role(role_ids, role["role_id"])
    return role_ids


def questionnaire_questions(config: dict[str, Any]) -> list[str]:
    questions: list[str] = []
    seen: set[str] = set()
    for role in config["roles"]:
        for rule in role["rules"]:
            if rule["type"] != "questionnaire":
                continue
            normalized = normalize_text(rule["question"])
            if normalized not in seen:
                seen.add(normalized)
                questions.append(rule["question"])
    return questions


def has_questionnaire(config: dict[str, Any]) -> bool:
    return any(
        rule["type"] == "questionnaire"
        for role in config["roles"]
        for rule in role["rules"]
    )
