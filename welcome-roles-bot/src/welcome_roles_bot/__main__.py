from __future__ import annotations

import os

from .bot import WelcomeRolesBot
from .config import ConfigStore
from .storage import SQLiteStore


def main() -> None:
    token = os.environ.get("DISCORD_BOT_TOKEN")
    if not token:
        raise SystemExit("DISCORD_BOT_TOKEN est requis")
    config_store = ConfigStore(os.environ.get("BOT_CONFIG_PATH", "config/roles.json"))
    storage = SQLiteStore(os.environ.get("BOT_DATA_PATH", "data/bot.sqlite"))
    bot = WelcomeRolesBot(config_store, storage)
    try:
        bot.run(token)
    finally:
        storage.close()


if __name__ == "__main__":
    main()
