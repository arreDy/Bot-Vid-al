from __future__ import annotations

import copy
import json
import os
import tempfile
from pathlib import Path
from typing import Any, Callable

DEFAULT_WELCOME_MESSAGE = "Bienvenue {member} sur {guild} !"
DEFAULT_CONFIG: dict[str, Any] = {
    "welcome_message": DEFAULT_WELCOME_MESSAGE,
    "welcome_channel_id": None,
    "roles": [],
}


class ConfigError(ValueError):
    pass


def _is_discord_id(value: Any) -> bool:
    return isinstance(value, str) and bool(value) and value.isdigit()


def _require_text(value: Any, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{label} doit être un texte non vide")
    return value


def _reject_unknown(mapping: dict[str, Any], allowed: set[str], label: str) -> None:
    unknown = set(mapping) - allowed
    if unknown:
        names = ", ".join(sorted(unknown))
        raise ConfigError(f"Champs inconnus dans {label} : {names}")


def validate_config(data: Any) -> dict[str, Any]:
    if not isinstance(data, dict):
        raise ConfigError("La configuration doit être un objet JSON")
    _reject_unknown(data, {"welcome_message", "welcome_channel_id", "roles"}, "la configuration")

    welcome_message = data.get("welcome_message", DEFAULT_WELCOME_MESSAGE)
    _require_text(welcome_message, "welcome_message")

    welcome_channel_id = data.get("welcome_channel_id")
    if welcome_channel_id is not None and not _is_discord_id(welcome_channel_id):
        raise ConfigError("welcome_channel_id doit être nul ou un identifiant Discord")

    raw_roles = data.get("roles", [])
    if not isinstance(raw_roles, list):
        raise ConfigError("roles doit être une liste")

    roles: list[dict[str, Any]] = []
    for role_index, raw_role in enumerate(raw_roles):
        label = f"roles[{role_index}]"
        if not isinstance(raw_role, dict):
            raise ConfigError(f"{label} doit être un objet")
        _reject_unknown(raw_role, {"role_id", "name", "rules"}, label)
        role_id = raw_role.get("role_id")
        if not _is_discord_id(role_id):
            raise ConfigError(f"{label}.role_id doit être un identifiant Discord")
        name = _require_text(raw_role.get("name"), f"{label}.name")
        raw_rules = raw_role.get("rules")
        if not isinstance(raw_rules, list) or not raw_rules:
            raise ConfigError(f"{label}.rules doit être une liste non vide")

        rules: list[dict[str, Any]] = []
        for rule_index, raw_rule in enumerate(raw_rules):
            rule_label = f"{label}.rules[{rule_index}]"
            if not isinstance(raw_rule, dict):
                raise ConfigError(f"{rule_label} doit être un objet")
            rule_type = raw_rule.get("type")
            if rule_type == "reaction":
                _reject_unknown(raw_rule, {"type", "message_id", "emoji"}, rule_label)
                message_id = raw_rule.get("message_id")
                if not _is_discord_id(message_id):
                    raise ConfigError(f"{rule_label}.message_id doit être un identifiant Discord")
                rules.append({
                    "type": "reaction",
                    "message_id": message_id,
                    "emoji": _require_text(raw_rule.get("emoji"), f"{rule_label}.emoji"),
                })
            elif rule_type == "questionnaire":
                _reject_unknown(raw_rule, {"type", "question", "answer"}, rule_label)
                rules.append({
                    "type": "questionnaire",
                    "question": _require_text(raw_rule.get("question"), f"{rule_label}.question"),
                    "answer": _require_text(raw_rule.get("answer"), f"{rule_label}.answer"),
                })
            elif rule_type == "automatic":
                _reject_unknown(raw_rule, {"type", "account_age_days_min"}, rule_label)
                minimum_age = raw_rule.get("account_age_days_min")
                if isinstance(minimum_age, bool) or not isinstance(minimum_age, int) or minimum_age < 0:
                    raise ConfigError(f"{rule_label}.account_age_days_min doit être un entier positif ou nul")
                rules.append({"type": "automatic", "account_age_days_min": minimum_age})
            else:
                raise ConfigError(f"{rule_label}.type doit être reaction, questionnaire ou automatic")
        roles.append({"role_id": role_id, "name": name, "rules": rules})

    return {
        "welcome_message": welcome_message,
        "welcome_channel_id": welcome_channel_id,
        "roles": roles,
    }


class ConfigStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def load(self) -> dict[str, Any]:
        if not self.path.exists():
            return copy.deepcopy(DEFAULT_CONFIG)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as error:
            raise ConfigError(f"Impossible de lire {self.path}: {error}") from error
        return validate_config(data)

    def save(self, config: dict[str, Any]) -> dict[str, Any]:
        normalized = validate_config(config)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=self.path.parent,
            prefix=f".{self.path.name}.",
            suffix=".tmp",
        )
        try:
            with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
                json.dump(normalized, handle, ensure_ascii=False, indent=2)
                handle.write("\n")
            os.replace(temporary_name, self.path)
        except Exception:
            try:
                os.unlink(temporary_name)
            except FileNotFoundError:
                pass
            raise
        return normalized

    def update(self, mutator: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
        config = self.load()
        mutator(config)
        return self.save(config)

    def set_welcome_message(self, message: str) -> dict[str, Any]:
        def mutate(config: dict[str, Any]) -> None:
            config["welcome_message"] = message

        return self.update(mutate)

    def set_welcome_channel(self, channel_id: str) -> dict[str, Any]:
        def mutate(config: dict[str, Any]) -> None:
            config["welcome_channel_id"] = channel_id

        return self.update(mutate)

    def add_role_rule(self, role_id: str, name: str | None, rule: dict[str, Any]) -> dict[str, Any]:
        def mutate(config: dict[str, Any]) -> None:
            role = next((item for item in config["roles"] if item["role_id"] == role_id), None)
            if role is None:
                role = {"role_id": role_id, "name": name or role_id, "rules": []}
                config["roles"].append(role)
            elif name:
                role["name"] = name
            if rule not in role["rules"]:
                role["rules"].append(rule)

        return self.update(mutate)

    def remove_role(self, role_id: str) -> dict[str, Any]:
        def mutate(config: dict[str, Any]) -> None:
            config["roles"] = [role for role in config["roles"] if role["role_id"] != role_id]

        return self.update(mutate)
