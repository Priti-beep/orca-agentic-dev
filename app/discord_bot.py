"""Natural-message Discord adapter for the local ORCA text companion.
Only the configured owner is processed; no slash command or mention is required.
"""
import asyncio
import logging
import os

import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

from app import memory, postgres_memory
from app.companion import Companion
from app.avatar import update_companion_panel
from app.learning import reflect_new_conversations
from app.local_llm import LocalModelError, OllamaClient

load_dotenv()
logging.basicConfig(
    level=os.getenv("ORCA_LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("orca.discord")

TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()
OWNER_ID = int(os.getenv("ORCA_DISCORD_OWNER_ID", "0") or "0")
GUILD_ID = int(os.getenv("ORCA_DISCORD_GUILD_ID", "0") or "0")
CHANNEL_ID = int(os.getenv("ORCA_DISCORD_CHANNEL_ID", "0") or "0")
CHANNEL_NAME = os.getenv("ORCA_DISCORD_CHANNEL_NAME", "partner").strip().lower()
REFLECTION_HOURS = max(1, int(os.getenv("ORCA_REFLECTION_INTERVAL_HOURS", "24")))
ORCA_LAUNCH_URL = os.getenv("ORCA_LAUNCH_URL", "").strip() or "https://orca-launcher.creativestudio1405.workers.dev"

if not TOKEN:
    raise RuntimeError("DISCORD_BOT_TOKEN is missing. Add it to your local .env file.")
if not OWNER_ID:
    raise RuntimeError("ORCA_DISCORD_OWNER_ID is missing. Set it to your Discord user ID.")

intents = discord.Intents.none()
intents.guilds = True
intents.messages = True
intents.message_content = True



def build_launch_view():
    """A link button works even while the Discord gateway bot is offline."""
    if not ORCA_LAUNCH_URL:
        return None
    view = discord.ui.View(timeout=None)
    view.add_item(discord.ui.Button(label="Start ORCA", style=discord.ButtonStyle.link, emoji="🐋", url=ORCA_LAUNCH_URL))
    return view

class OrcaDiscordBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)
        self.model = OllamaClient()
        self.companion = Companion(self.model)
        self.reply_lock = asyncio.Lock()
        # Ignore duplicate gateway deliveries during reconnects.
        self.processed_message_ids = set()

    async def setup_hook(self):
        memory.initialize()
        if os.getenv('DATABASE_URL', '').strip():
            await asyncio.to_thread(postgres_memory.initialize)
            logger.info('Neon transcript storage initialized.')
        else:
            logger.warning('DATABASE_URL is absent; Discord transcript persistence is disabled.')
        if GUILD_ID:
            guild = discord.Object(id=GUILD_ID)
            self.tree.copy_global_to(guild=guild)
            await self.tree.sync(guild=guild)
            logger.info("Synced ORCA slash commands to test guild %s", GUILD_ID)
        else:
            await self.tree.sync()
            logger.info("Synced global ORCA slash commands; Discord propagation may take time.")
        daily_reflection.start()

    async def on_ready(self):
        logger.info("ORCA connected to Discord as %s (ID: %s)", self.user, self.user.id)
        # Create/reuse and pin the companion panel as soon as the gateway is online.
        channel = self.get_channel(CHANNEL_ID) if CHANNEL_ID else None
        if channel is None:
            matches = [
                candidate
                for guild in self.guilds
                for candidate in guild.text_channels
                if candidate.name.lower() == CHANNEL_NAME
            ]
            if len(matches) == 1:
                channel = matches[0]
            elif len(matches) > 1:
                logger.warning(
                    "Found multiple #%s channels; set ORCA_DISCORD_CHANNEL_ID to choose one.",
                    CHANNEL_NAME,
                )
            else:
                logger.warning(
                    "Could not find #%s; set ORCA_DISCORD_CHANNEL_ID or ORCA_DISCORD_CHANNEL_NAME.",
                    CHANNEL_NAME,
                )
        if channel is not None:
            try:
                panel = await update_companion_panel(channel, "", "")
                launch_view = build_launch_view()
                if launch_view:
                    await panel.edit(view=launch_view)
                logger.info("ORCA companion panel is ready in #%s.", channel.name)
                if os.getenv('DATABASE_URL', '').strip():
                    result = await postgres_memory.import_channel_history(channel, OWNER_ID, self.user.id)
                    logger.info('Discord history import complete: %s', result)
            except discord.Forbidden:
                logger.warning(
                    "Cannot create/pin the ORCA panel in #%s. Grant View Channel, Send Messages, "
                    "Embed Links, Read Message History, and Manage Messages permissions.",
                    getattr(channel, "name", "configured channel"),
                )
            except Exception:
                logger.exception("Could not initialize the ORCA companion panel on startup")


bot = OrcaDiscordBot()


def owner_only(interaction: discord.Interaction) -> bool:
    return interaction.user is not None and interaction.user.id == OWNER_ID


async def send_long(interaction: discord.Interaction, text: str, *, ephemeral: bool = False):
    chunks = [text[i:i + 1900] for i in range(0, len(text), 1900)] or ["(No response text.)"]
    await interaction.followup.send(chunks[0], ephemeral=ephemeral)
    for chunk in chunks[1:]:
        await interaction.followup.send(chunk, ephemeral=ephemeral)


@bot.event
async def on_message(message: discord.Message):
    # Ignore bots/webhooks and everyone except the configured owner.
    if message.author.bot or message.webhook_id is not None:
        return
    if message.author.id != OWNER_ID:
        return
    if message.id in bot.processed_message_ids:
        logger.info('Ignoring duplicate Discord event for message %s', message.id)
        return
    bot.processed_message_ids.add(message.id)
    if len(bot.processed_message_ids) > 5000:
        bot.processed_message_ids.clear()
        bot.processed_message_ids.add(message.id)
    text = (message.content or '').strip()
    if not text:
        return

    conversation_id = f'discord:{OWNER_ID}:{message.channel.id}'
    try:
        async with bot.reply_lock:
            async with message.channel.typing():
                result = await bot.companion.reply(conversation_id, text)
            response = result['reply'].strip()
            if os.getenv('DATABASE_URL', '').strip():
                await asyncio.to_thread(
                    postgres_memory.save_discord_message,
                    message_id=message.id,
                    conversation_id=conversation_id,
                    channel_id=message.channel.id,
                    guild_id=getattr(message.guild, 'id', None),
                    role='user', author_id=message.author.id,
                    content=text, created_at=message.created_at,
                )
            try:
                panel = await update_companion_panel(message.channel, text, response)
                launch_view = build_launch_view()
                if launch_view:
                    await panel.edit(view=launch_view)
            except Exception:
                # Avatar updates must never prevent the normal companion reply.
                logger.exception('Could not update the pinned ORCA companion panel')
            chunks = [response[i:i + 1900] for i in range(0, len(response), 1900)]
            for chunk in chunks:
                sent = await message.reply(chunk, mention_author=False)
                if os.getenv('DATABASE_URL', '').strip():
                    await asyncio.to_thread(
                        postgres_memory.save_discord_message,
                        message_id=sent.id,
                        conversation_id=conversation_id,
                        channel_id=message.channel.id,
                        guild_id=getattr(message.guild, 'id', None),
                        role='assistant', author_id=self.user.id,
                        content=chunk, created_at=sent.created_at,
                    )
    except LocalModelError as exc:
        logger.warning('Local model unavailable: %s', exc)
        await message.reply('My local brain is unavailable. Check that Ollama is running.', mention_author=False)
    except Exception:
        logger.exception('Failed to process ordinary Discord message')
        await message.reply('I hit a local error. Check the ORCA terminal logs.', mention_author=False)

@bot.tree.command(name="panel", description="Create or refresh the pinned ORCA companion panel in this channel.")
async def panel_command(interaction: discord.Interaction):
    if not owner_only(interaction):
        await interaction.response.send_message("This private ORCA instance is restricted to its owner.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        channel = interaction.channel
        panel = await update_companion_panel(channel, "", "")
        view = build_launch_view()
        if view:
            await panel.edit(view=view)
        # Re-fetch pins: Message.pinned can be stale after Message.pin().
        pinned_messages = await channel.pins()
        pinned = any(message.id == panel.id for message in pinned_messages)
        status = "created and pinned" if pinned else "created, but not pinned"
        await interaction.followup.send(
            f"ORCA panel {status} in #{getattr(channel, 'name', 'this channel')}. "
            + ("" if pinned else "Grant Manage Messages and Read Message History to the bot, then run /panel again."),
            ephemeral=True,
        )
    except discord.Forbidden:
        await interaction.followup.send(
            "Discord blocked the panel action. In Server Settings → Roles/Channel Permissions, "
            "grant the ORCA bot View Channel, Send Messages, Embed Links, Read Message History, and Manage Messages.",
            ephemeral=True,
        )
    except Exception:
        logger.exception("Manual ORCA panel initialization failed")
        await interaction.followup.send("I couldn't create the panel. Check the GitHub Actions run logs for the exact error.", ephemeral=True)


@bot.tree.command(name="nandu", description="Chat with Nandu, running on your local AI model.")
@app_commands.describe(message="What would you like to talk about?")
async def nandu(interaction: discord.Interaction, message: str):
    if not owner_only(interaction):
        await interaction.response.send_message("This private ORCA instance is restricted to its owner.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        result = await bot.companion.reply(f"discord:{OWNER_ID}", message)
        await send_long(interaction, result["reply"], ephemeral=True)
    except LocalModelError as exc:
        await interaction.followup.send(f"Local model unavailable: {exc}", ephemeral=True)
    except Exception:
        logger.exception("Discord /nandu failed")
        await interaction.followup.send("I hit an unexpected local error. Check the ORCA terminal logs.", ephemeral=True)


@bot.tree.command(name="remember", description="Save an explicit fact or preference to Nandu's local memory.")
@app_commands.describe(fact="The exact fact or preference Nandu should remember.")
async def remember(interaction: discord.Interaction, fact: str):
    if not owner_only(interaction):
        await interaction.response.send_message("This private ORCA instance is restricted to its owner.", ephemeral=True)
        return
    created = await asyncio.to_thread(memory.save_memory, fact, "explicit_discord")
    await interaction.response.send_message(
        "Saved to local memory. 💙" if created else "That memory is already saved.",
        ephemeral=True,
    )


@bot.tree.command(name="memories", description="Show the memories stored by your local ORCA instance.")
async def memories_command(interaction: discord.Interaction):
    if not owner_only(interaction):
        await interaction.response.send_message("This private ORCA instance is restricted to its owner.", ephemeral=True)
        return
    items = await asyncio.to_thread(memory.list_memories, 30)
    if not items:
        await interaction.response.send_message("I haven't saved any long-term memories yet.", ephemeral=True)
        return
    body = "\n".join(f"• {item['content']}  [{item['source']}]" for item in items)
    await interaction.response.send_message(body[:1900], ephemeral=True)


@bot.tree.command(name="reflect", description="Ask Nandu to learn from recent conversations.")
async def reflect_command(interaction: discord.Interaction):
    if not owner_only(interaction):
        await interaction.response.send_message("This private ORCA instance is restricted to its owner.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True, thinking=True)
    try:
        result = await reflect_new_conversations(bot.model)
        await interaction.followup.send(
            f"Reflection complete. Reviewed {result['processed']} messages and saved {result['saved']} new memories.",
            ephemeral=True,
        )
    except LocalModelError as exc:
        await interaction.followup.send(f"Local model unavailable: {exc}", ephemeral=True)
    except Exception:
        logger.exception("Manual reflection failed")
        await interaction.followup.send("Reflection failed. Check the local ORCA terminal logs.", ephemeral=True)


@tasks.loop(hours=REFLECTION_HOURS)
async def daily_reflection():
    try:
        result = await reflect_new_conversations(bot.model)
        logger.info("Daily reflection: %s", result)
    except LocalModelError as exc:
        logger.warning("Daily reflection skipped; local model unavailable: %s", exc)
    except Exception:
        logger.exception("Daily reflection failed")


@daily_reflection.before_loop
async def before_daily_reflection():
    await bot.wait_until_ready()


if __name__ == "__main__":
    bot.run(TOKEN, log_handler=None)
