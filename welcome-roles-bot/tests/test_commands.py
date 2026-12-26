import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

from welcome_roles_bot.bot import WelcomeRolesBot
from welcome_roles_bot.config import ConfigStore
from welcome_roles_bot.storage import SQLiteStore


class FakeRole:
    def __init__(self, role_id=123456789012345678):
        self.id = role_id
        self.managed = False
        self.mention = f"<@&{role_id}>"

    def is_default(self):
        return False


class FakeMember:
    def __init__(self):
        self.id = 1
        self.guild = SimpleNamespace(me=None)
        self.roles = []
        self.mention = "@membre"
        self.add_roles = AsyncMock()
        self.remove_roles = AsyncMock()


class CommandTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.storage = SQLiteStore(":memory:")
        self.bot = WelcomeRolesBot(
            ConfigStore(Path(self.temporary_directory.name) / "roles.json"),
            self.storage,
        )

    async def asyncTearDown(self):
        await self.bot.close()
        self.storage.close()
        self.temporary_directory.cleanup()

    async def test_requested_commands_are_registered(self):
        self.bot.tree.sync = AsyncMock()
        await self.bot.setup_hook()
        commands = {command.name: command for command in self.bot.tree.get_commands()}
        self.assertTrue({"welcome", "welcome-channel", "roleadd", "rolerm"}.issubset(commands))
        self.assertEqual([parameter.name for parameter in commands["welcome"].parameters], ["message"])
        self.assertEqual([parameter.name for parameter in commands["welcome-channel"].parameters], ["channel"])
        self.assertEqual([parameter.name for parameter in commands["roleadd"].parameters], ["member", "role"])
        self.assertEqual([parameter.name for parameter in commands["rolerm"].parameters], ["member", "role"])

    async def test_add_and_remove_role(self):
        role = FakeRole()
        member = FakeMember()
        self.assertTrue(await self.bot.change_member_role(member, role, add=True))
        member.add_roles.assert_awaited_once()
        member.roles.append(role)
        self.assertTrue(await self.bot.change_member_role(member, role, add=False))
        member.remove_roles.assert_awaited_once()

    async def test_managed_role_is_rejected(self):
        role = FakeRole()
        role.managed = True
        member = FakeMember()
        self.assertFalse(await self.bot.change_member_role(member, role, add=True))
        member.add_roles.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
