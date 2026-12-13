"""Natural-message Discord adapter for the local ORCA text companion.
Only the configured owner is processed; no slash command or mention is required.
"""
import asyncio
import logging
import os

import discord
import httpx
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

from app import memory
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
REFLECTION_HOURS = max(1, int(os.getenv("ORCA_REFLECTION_INTERVAL_HOURS", "24")))
GITHUB_TOKEN = os.getenv("ORCA_GITHUB_TOKEN", "").strip()
GITHUB_REPOSITORY = os.getenv("ORCA_GITHUB_REPOSITORY", "Priti-beep/orca-agentic-dev").strip()
GITHUB_WORKFLOW = "orca-session.yml"
GITHUB_REF = "main"

if not TOKEN:
    raise RuntimeError("DISCORD_BOT_TOKEN is missing. Add it to your local .env file.")
if not OWNER_ID:
    raise RuntimeError("ORCA_DISCORD_OWNER_ID is missing. Set it to your Discord user ID.")

intents = discord.Intents.none()
intents.guilds = True
intents.messages = True
intents.message_content = True



async def dispatch_orca_session() -> str:
    """Start the GitHub-hosted ORCA runner, avoiding duplicate active sessions."""
    if not GITHUB_TOKEN:
        raise RuntimeError("ORCA_GITHUB_TOKEN is missing. Add a fine-grained GitHub token with Actions read/write access.")
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {GITHUB_TOKEN}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    base = f"https://api.github.com/repos/{GITHUB_REPOSITORY}/actions/workflows/{GITHUB_WORKFLOW}"
    async with httpx.AsyncClient(timeout=25) as client:
        current = await client.get(f"{base}/runs", headers=headers, params={"per_page": 20})
        current.raise_for_status()
        for run in current.json().get("workflow_runs", []):
            if run.get("status") in {"queued", "in_progress"}:
                return f"ORCA already has a session {run['status']}. No duplicate was started."
        response = await client.post(f"{base}/dispatches", headers=headers, json={"ref": GITHUB_REF})
        if response.status_code != 204:
            response.raise_for_status()
            raise RuntimeError(f"GitHub returned unexpected status {response.status_code}")
    return "Launch request accepted by GitHub. Ollama is starting; ORCA should appear online after startup."

class OrcaLaunchView(discord.ui.View):
    """Persistent launch control shown on ORCA's companion panel."""
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Start ORCA", style=discord.ButtonStyle.success, emoji="🐋", custom_id="orca:launch-session")
    async def launch(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not owner_only(interaction):
            await interaction.response.send_message("This private ORCA control is restricted to its owner.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            result = await dispatch_orca_session()
            await interaction.followup.send(result, ephemeral=True)
        except httpx.HTTPStatusError as exc:
            logger.exception("GitHub rejected ORCA launch request")
            await interaction.followup.send(f"GitHub rejected the launch request (HTTP {exc.response.status_code}). Check the token's Actions permissions.", ephemeral=True)
        except Exception as exc:
            logger.exception("Could not launch ORCA")
            await interaction.followup.send(f"Could not start ORCA: {exc}", ephemeral=True)

class OrcaDiscordBot(commands.Bot):
    def __init__(self):
        super().__init__(command_prefix="!", intents=intents)
        self.model = OllamaClient()
        self.companion = Companion(self.model)
        self.reply_lock = asyncio.Lock()

    async def setup_hook(self):
        memory.initialize()
        self.add_view(OrcaLaunchView())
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
    text = (message.content or '').strip()
    if not text:
        return

    conversation_id = f'discord:{OWNER_ID}:{message.channel.id}'
    try:
        async with bot.reply_lock:
            async with message.channel.typing():
                result = await bot.companion.reply(conversation_id, text)
            response = result['reply'].strip()
            try:
                panel = await update_companion_panel(message.channel, text, response)
                await panel.edit(view=OrcaLaunchView())
            except Exception:
                # Avatar updates must never prevent the normal companion reply.
                logger.exception('Could not update the pinned ORCA companion panel')
            chunks = [response[i:i + 1900] for i in range(0, len(response), 1900)]
            for chunk in chunks:
                await message.reply(chunk, mention_author=False)
    except LocalModelError as exc:
        logger.warning('Local model unavailable: %s', exc)
        await message.reply('My local brain is unavailable. Check that Ollama is running.', mention_author=False)
    except Exception:
        logger.exception('Failed to process ordinary Discord message')
        await message.reply('I hit a local error. Check the ORCA terminal logs.', mention_author=False)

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
