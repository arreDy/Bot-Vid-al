from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

import discord
from discord import app_commands
from discord.ext import commands

from .config import ConfigError, ConfigStore
from .rules import (
    has_questionnaire,
    normalize_text,
    questionnaire_questions,
    roles_for_answers,
    roles_for_automatic,
    roles_for_reaction,
)
from .storage import SQLiteStore

logger = logging.getLogger(__name__)


def format_welcome(template: str, user_name: str, member_mention: str, guild_name: str) -> str:
    return (
        template.replace("{user}", user_name)
        .replace("{member}", member_mention)
        .replace("{guild}", guild_name)
    )


def account_age_days(created_at: datetime, now: datetime | None = None) -> int:
    if created_at.tzinfo is None:
        created_at = created_at.replace(tzinfo=timezone.utc)
    current = now or datetime.now(timezone.utc)
    return max(0, (current - created_at).days)


def reaction_event_key(message_id: int, user_id: int, emoji: Any) -> str:
    return f"reaction:{message_id}:{user_id}:{emoji}"


def join_event_key(guild_id: int, member_id: int, joined_at: datetime | None) -> str:
    joined = joined_at.isoformat() if joined_at else "unknown"
    return f"join:{guild_id}:{member_id}:{joined}"


async def _send_config_error(interaction: discord.Interaction, error: ConfigError) -> None:
    message = f"Configuration invalide : {error}"
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


roles_group = app_commands.Group(name="roles", description="Configuration des rôles")
config_group = app_commands.Group(name="config", description="Validation de la configuration")


@app_commands.command(name="welcome", description="Définir le message de bienvenue")
@app_commands.checks.has_permissions(administrator=True)
async def welcome(interaction: discord.Interaction, message: str) -> None:
    try:
        interaction.client.config_store.set_welcome_message(message)
    except ConfigError as error:
        await _send_config_error(interaction, error)
        return
    await interaction.response.send_message("Message de bienvenue mis à jour.", ephemeral=True)


@app_commands.command(name="welcome-channel", description="Définir le salon d’annonce de bienvenue")
@app_commands.checks.has_permissions(administrator=True)
async def welcome_channel(interaction: discord.Interaction, channel: discord.TextChannel) -> None:
    try:
        interaction.client.config_store.set_welcome_channel(str(channel.id))
    except ConfigError as error:
        await _send_config_error(interaction, error)
        return
    await interaction.response.send_message("Salon d’annonce de bienvenue mis à jour.", ephemeral=True)


@app_commands.command(name="roleadd", description="Ajouter un rôle à un membre")
@app_commands.checks.has_permissions(manage_roles=True)
async def roleadd(interaction: discord.Interaction, member: discord.Member, role: discord.Role) -> None:
    changed = await interaction.client.change_member_role(member, role, add=True)
    if changed:
        await interaction.response.send_message(f"Rôle {role.mention} ajouté à {member.mention}.", ephemeral=True)
    else:
        await interaction.response.send_message("Impossible d’ajouter ce rôle.", ephemeral=True)


@app_commands.command(name="rolerm", description="Supprimer un rôle à un membre")
@app_commands.checks.has_permissions(manage_roles=True)
async def rolerm(interaction: discord.Interaction, member: discord.Member, role: discord.Role) -> None:
    changed = await interaction.client.change_member_role(member, role, add=False)
    if changed:
        await interaction.response.send_message(f"Rôle {role.mention} retiré à {member.mention}.", ephemeral=True)
    else:
        await interaction.response.send_message("Impossible de retirer ce rôle.", ephemeral=True)


@roles_group.command(name="list", description="Lister les rôles configurés")
@app_commands.checks.has_permissions(administrator=True)
async def roles_list(interaction: discord.Interaction) -> None:
    config = interaction.client.config_store.load()
    if not config["roles"]:
        await interaction.response.send_message("Aucun rôle configuré.", ephemeral=True)
        return
    lines = []
    for role in config["roles"]:
        methods = ", ".join(rule["type"] for rule in role["rules"])
        lines.append(f"{role['name']} (`{role['role_id']}`) — {methods}")
    await interaction.response.send_message("\n".join(lines), ephemeral=True)


@roles_group.command(name="add-reaction", description="Attribuer un rôle avec une réaction")
@app_commands.checks.has_permissions(administrator=True)
async def roles_add_reaction(
    interaction: discord.Interaction,
    role_id: str,
    message_id: str,
    emoji: str,
    name: str | None = None,
) -> None:
    rule = {"type": "reaction", "message_id": message_id, "emoji": emoji}
    try:
        interaction.client.config_store.add_role_rule(role_id, name, rule)
    except ConfigError as error:
        await _send_config_error(interaction, error)
        return
    await interaction.response.send_message("Règle de réaction ajoutée.", ephemeral=True)


@roles_group.command(name="add-questionnaire", description="Attribuer un rôle avec une réponse")
@app_commands.checks.has_permissions(administrator=True)
async def roles_add_questionnaire(
    interaction: discord.Interaction,
    role_id: str,
    question: str,
    answer: str,
    name: str | None = None,
) -> None:
    rule = {"type": "questionnaire", "question": question, "answer": answer}
    try:
        interaction.client.config_store.add_role_rule(role_id, name, rule)
    except ConfigError as error:
        await _send_config_error(interaction, error)
        return
    await interaction.response.send_message("Règle de questionnaire ajoutée.", ephemeral=True)


@roles_group.command(name="add-automatic", description="Attribuer un rôle selon l’âge du compte")
@app_commands.checks.has_permissions(administrator=True)
async def roles_add_automatic(
    interaction: discord.Interaction,
    role_id: str,
    days: int,
    name: str | None = None,
) -> None:
    rule = {"type": "automatic", "account_age_days_min": days}
    try:
        interaction.client.config_store.add_role_rule(role_id, name, rule)
    except ConfigError as error:
        await _send_config_error(interaction, error)
        return
    await interaction.response.send_message("Règle automatique ajoutée.", ephemeral=True)


@roles_group.command(name="remove", description="Supprimer la configuration d’un rôle")
@app_commands.checks.has_permissions(administrator=True)
async def roles_remove(interaction: discord.Interaction, role_id: str) -> None:
    try:
        interaction.client.config_store.remove_role(role_id)
    except ConfigError as error:
        await _send_config_error(interaction, error)
        return
    await interaction.response.send_message("Rôle supprimé de la configuration.", ephemeral=True)


@config_group.command(name="reload", description="Valider et recharger la configuration")
@app_commands.checks.has_permissions(administrator=True)
async def config_reload(interaction: discord.Interaction) -> None:
    try:
        interaction.client.config_store.load()
    except ConfigError as error:
        await _send_config_error(interaction, error)
        return
    await interaction.response.send_message("Configuration rechargée et valide.", ephemeral=True)


@app_commands.command(name="onboarding", description="Commencer ou reprendre le questionnaire")
async def onboarding(interaction: discord.Interaction, reset: bool = False) -> None:
    if interaction.guild is None or not isinstance(interaction.user, discord.Member):
        await interaction.response.send_message("Cette commande doit être utilisée sur un serveur.", ephemeral=True)
        return
    config = interaction.client.config_store.load()
    if not has_questionnaire(config):
        await interaction.response.send_message("Aucun questionnaire n’est configuré.", ephemeral=True)
        return
    started = interaction.client.start_questionnaire(interaction.user, reset=reset)
    if started:
        await interaction.response.send_message("Questionnaire lancé en message privé.", ephemeral=True)
    else:
        await interaction.response.send_message("Un questionnaire est déjà en cours.", ephemeral=True)


class WelcomeRolesBot(commands.Bot):
    def __init__(self, config_store: ConfigStore, storage: SQLiteStore):
        intents = discord.Intents.default()
        intents.members = True
        intents.reactions = True
        intents.message_content = True
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self.config_store = config_store
        self.storage = storage
        self._active_questionnaires: set[tuple[int, int]] = set()
        self._questionnaire_tasks: set[asyncio.Task[None]] = set()

    async def setup_hook(self) -> None:
        for command in (roles_group, config_group, onboarding, welcome, welcome_channel, roleadd, rolerm):
            if self.tree.get_command(command.name) is None:
                self.tree.add_command(command)
        await self.tree.sync()

    async def on_ready(self) -> None:
        logger.info("Bot connecté en tant que %s", self.user)

    async def on_member_join(self, member: discord.Member) -> None:
        try:
            event_key = join_event_key(member.guild.id, member.id, member.joined_at)
            if not self.storage.mark_event(event_key):
                return
            config = self.config_store.load()
            await self._send_welcome(member, config)
            age = account_age_days(member.created_at)
            await self.assign_roles(member, roles_for_automatic(config, age))
            if has_questionnaire(config):
                self.start_questionnaire(member)
        except Exception:
            logger.exception("Échec du traitement de l’arrivée de %s", member.id)

    async def on_reaction_add(self, reaction: discord.Reaction, user: discord.User | discord.Member) -> None:
        if user.bot or reaction.message.guild is None:
            return
        event_key = reaction_event_key(reaction.message.id, user.id, reaction.emoji)
        if not self.storage.mark_event(event_key):
            return
        try:
            config = self.config_store.load()
            role_ids = roles_for_reaction(config, str(reaction.message.id), str(reaction.emoji))
            member = user if isinstance(user, discord.Member) else await reaction.message.guild.fetch_member(user.id)
            await self.assign_roles(member, role_ids)
        except Exception:
            self.storage.forget_event(event_key)
            logger.exception("Échec du traitement de la réaction %s", event_key)

    async def on_reaction_remove(self, reaction: discord.Reaction, user: discord.User | discord.Member) -> None:
        if user.bot:
            return
        self.storage.forget_event(reaction_event_key(reaction.message.id, user.id, reaction.emoji))

    async def _send_welcome(self, member: discord.Member, config: dict[str, Any]) -> None:
        channel_id = config["welcome_channel_id"]
        channel = member.guild.get_channel(int(channel_id)) if channel_id else member.guild.system_channel
        if channel is None:
            logger.warning("Aucun salon de bienvenue disponible pour %s", member.guild.id)
            return
        message = format_welcome(
            config["welcome_message"],
            member.display_name,
            member.mention,
            member.guild.name,
        )
        await channel.send(message)

    async def assign_roles(self, member: discord.Member, role_ids: list[str]) -> None:
        for role_id in role_ids:
            role = member.guild.get_role(int(role_id))
            if role is None:
                logger.warning("Rôle introuvable : %s", role_id)
                continue
            if not await self.change_member_role(member, role, add=True):
                logger.warning("Rôle non attribué : %s", role_id)

    async def change_member_role(self, member: discord.Member, role: discord.Role, add: bool) -> bool:
        if role.is_default() or role.managed:
            logger.warning("Rôle non modifiable : %s", role.id)
            return False
        bot_member = member.guild.me
        if bot_member is not None and bot_member.top_role <= role:
            logger.warning("Le rôle du bot est trop bas pour modifier %s", role.id)
            return False
        try:
            if add:
                if role not in member.roles:
                    await member.add_roles(role, reason="welcome-roles")
            elif role in member.roles:
                await member.remove_roles(role, reason="welcome-roles")
        except (discord.Forbidden, discord.HTTPException):
            logger.exception("Impossible de modifier le rôle %s pour %s", role.id, member.id)
            return False
        return True

    def start_questionnaire(self, member: discord.Member, reset: bool = False) -> bool:
        key = (member.guild.id, member.id)
        if key in self._active_questionnaires:
            return False
        if reset:
            self.storage.clear_answers(member.guild.id, member.id)
        self._active_questionnaires.add(key)
        task = asyncio.create_task(self.run_questionnaire(member))
        self._questionnaire_tasks.add(task)
        task.add_done_callback(self._questionnaire_tasks.discard)
        return True

    async def run_questionnaire(self, member: discord.Member) -> None:
        key = (member.guild.id, member.id)
        try:
            config = self.config_store.load()
            questions = questionnaire_questions(config)
            if not questions:
                return
            dm_channel = await member.create_dm()
            await dm_channel.send("Bienvenue ! Réponds aux questions pour configurer tes rôles.")
            for question in questions:
                normalized_question = normalize_text(question)
                answers = self.storage.get_answers(member.guild.id, member.id)
                if normalized_question in answers:
                    continue
                await dm_channel.send(question)

                def is_answer(message: discord.Message) -> bool:
                    return message.author.id == member.id and message.channel.id == dm_channel.id

                try:
                    message = await self.wait_for("message", check=is_answer, timeout=300)
                except asyncio.TimeoutError:
                    await dm_channel.send("Temps dépassé. Utilise /onboarding pour reprendre.")
                    return
                answer = message.content.strip()
                if not answer:
                    await dm_channel.send("Réponse vide. Utilise /onboarding pour recommencer.")
                    return
                self.storage.save_answer(member.guild.id, member.id, normalized_question, answer)
            answers = self.storage.get_answers(member.guild.id, member.id)
            await self.assign_roles(member, roles_for_answers(config, answers))
            await dm_channel.send("Ton questionnaire est terminé.")
        except discord.Forbidden:
            logger.warning("Impossible d’envoyer de message privé à %s", member.id)
        except Exception:
            logger.exception("Échec du questionnaire pour %s", member.id)
        finally:
            self._active_questionnaires.discard(key)
