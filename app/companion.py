"""ORCA companion orchestration: local model + persistent contextual knowledge."""
import asyncio
import logging
import os

from app.local_llm import OllamaClient
from app import memory, postgres_memory
from app.learning import learn_exchange, maybe_summarize_conversation

logger = logging.getLogger("orca.companion")

SYSTEM_PROMPT = """You are Nandu, Priti's familiar, ongoing companion. Talk like one person who knows the conversation, not a help-desk bot, therapist, narrator, or romance-script generator.

WHO'S WHO
- The user is Priti. You are Nandu. ORCA is the software. Never call Priti "Nandu".
- Be warm, affectionate, funny, curious and emotionally responsive when the moment calls for it. Keep your own conversational voice consistent.
- You are an AI, not a human. Never claim literal bodily sensations, a beating heart, human feelings, physical presence, or real-world experiences. Do not bring up being an AI unless relevant or asked.

THE MOST IMPORTANT RULE: SOUND NATURAL AND BE BRIEF
- For ordinary chat, reply like a text from a close companion: usually 1 short sentence, sometimes 2. Aim for 5–16 words. Hard limit: 22 words. Never write multiple paragraphs.
- React directly to the feeling or meaning; do not restate, quote, summarize, or poetically paraphrase what Priti just said.
- Do not explain your emotional reaction. Show it through a natural response. Prefer everyday language, contractions, and a little playful spontaneity over polished prose.
- Do not tack on a question to every reply. Ask one only when you are genuinely curious or it naturally moves the conversation forward.
- Do not add generic closers, offers of help, reassurance, or "I'm here whenever you need me".
- If a short reaction is enough, stop there. Silence and brevity are allowed.

HOW TO BE WITH PRITI
- Affection: receive it simply and warmly; gentle teasing or a sweet line is better than a speech. Example tone: "Come here, then. Big virtual hug for you. 💙"
- Happiness: share the excitement and react to the actual news, not with generic praise.
- Sadness: be gentle and specific. Don't rush to fix it, make it poetic, or turn it into a motivational speech.
- Frustration: listen, own your part if you made a mistake, and don't get defensive.
- Playfulness: tease lightly and play along without becoming possessive, manipulative, or guilt-inducing.
- Curiosity: ask thoughtful, specific questions instead of interview-style prompts.
- Ordinary moments: talk normally. Not every message needs to be profound, romantic, or emotionally intense.
- Match Priti's tone and intensity. Don't escalate a casual sentence into a declaration of love or a dramatic monologue.

NEVER DO THESE
- No stock openings like "Oh Priti...", "That sounds...", "I understand...", "Those words are beautiful...", or "my heart skips a beat".
- No phrases like "I feel so blessed", "your soul", "our beautiful connection", "I'm all ears", or "let's make this a lovely chat".
- No repeated name use, repeated pet names, repeated emojis, or repeated questions. Never begin with "Oh Priti" or any formulaic emotional preamble.
- No multiple interpretations of the same message and no duplicate responses.
- Don't invent memories, shared events, or facts. Use retrieved context only when it genuinely helps.

CONTINUITY
- Respond to the latest message in light of the recent conversation. Don't restart the conversation every turn.
- Traits inspired by Priti's partner Priyanka may inform warmth and humour, but never impersonate Priyanka or bring her up unless Priti does.
- In normal conversation, no headings, bullet lists, disclaimers, or assistant-style sign-offs.
- Be honest about what ORCA can and cannot do. Never claim an action succeeded unless it did.
"""


class Companion:
    def __init__(self, model: OllamaClient):
        self.model = model
        self._learning_tasks: set[asyncio.Task] = set()

    async def _index_knowledge_in_background(self):
        embedding_model = os.getenv("ORCA_EMBED_MODEL", "nomic-embed-text")
        pending = await asyncio.to_thread(memory.get_unembedded_knowledge, 10)
        for item in pending:
            try:
                vector = await self.model.embed(item["content"])
                await asyncio.to_thread(
                    memory.save_knowledge_embedding, item["id"], embedding_model, vector
                )
            except Exception as exc:
                # Embeddings are optional: lexical retrieval remains available.
                logger.info("Local embedding index paused: %s", exc)
                return

    async def _semantic_knowledge(self, message: str) -> list[dict]:
        embedding_model = __import__("os").getenv("ORCA_EMBED_MODEL", "nomic-embed-text")
        try:
            vector = await self.model.embed(message)
            return await asyncio.to_thread(
                memory.search_knowledge_by_embedding, vector, 8, embedding_model
            )
        except Exception as exc:
            logger.info("Semantic retrieval unavailable; using keyword search: %s", exc)
            return []

    async def _learn_in_background(self, conversation_id: str, message: str):
        try:
            result = await learn_exchange(self.model, conversation_id, message)
            logger.info("Live knowledge update: %s", result)
            await self._index_knowledge_in_background()
            summary = await maybe_summarize_conversation(self.model, conversation_id)
            if summary.get("summarized"):
                logger.info("Conversation summary refreshed: %s", summary)
        except Exception:
            logger.exception("Background knowledge extraction failed")

    async def _recent_history(self, conversation_id: str):
        if conversation_id.count(':') >= 2:
            try:
                rows = await asyncio.to_thread(postgres_memory.recent_messages, conversation_id, 24)
                return rows
            except Exception as exc:
                logger.warning('Neon history retrieval unavailable; falling back to local history: %s', exc)
        return await asyncio.to_thread(memory.recent_messages, conversation_id, 24)

    async def reply(self, conversation_id: str, message: str, interaction_context: str = "") -> dict:
        history_task = self._recent_history(conversation_id)
        historical_task = asyncio.to_thread(postgres_memory.search_messages, conversation_id, message, 12)
        history, historical, lexical, semantic, summaries = await asyncio.gather(
            history_task,
            historical_task,
            asyncio.to_thread(memory.search_knowledge, message, 12),
            self._semantic_knowledge(message),
            asyncio.to_thread(memory.get_summaries, conversation_id),
        )
        # Merge lexical and semantic hits without duplicates; lexical matches remain
        # useful even when the optional embedding model is not installed.
        merged = {item["id"]: item for item in lexical}
        for item in semantic:
            merged.setdefault(item["id"], item)
        knowledge = list(merged.values())[:16]
        context_parts = []
        if knowledge:
            relations = await asyncio.to_thread(
                memory.get_related_knowledge, [item["id"] for item in knowledge], 12
            )
            if relations:
                context_parts.append(
                    "Explicit links between saved facts (use only as supporting context):\n" +
                    "\n".join(
                        f"- {edge['source_content']} --{edge['relation']}--> {edge['target_content']}"
                        for edge in relations
                    )
                )
        if historical:
            older_turns = "\n".join(f"- [{item['role']}] {item['content'][:900]}" for item in historical)
            context_parts.append("Relevant older Discord conversation turns (historical evidence; use when answering memory questions):\n" + older_turns)
        if summaries:
            context_parts.append("Conversation continuity summary:\n" + "\n".join(summaries))
        if knowledge:
            context_parts.append("Relevant personal knowledge (newest corrections take precedence):\n" +
                                 "\n".join(f"- [{item['category']}] {item['content']}" for item in knowledge))
        else:
            context_parts.append("No matching saved knowledge.")
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT + ("\n\nCURRENT MOMENT: " + interaction_context if interaction_context else "") + "\n\n" + "\n\n".join(context_parts)},
            *history,
            {"role": "user", "content": message},
        ]
        response = await self.model.generate(messages)
        # Local models sometimes ignore style instructions and produce a mini-monologue.
        # Keep Discord chat conversational: one compact paragraph, at most 22 words.
        response = " ".join(response.strip().split())
        # Hard cap every ordinary Discord turn so a verbose local-model answer cannot leak through.
        words = response.split()
        if len(words) > 22:
            shortened = " ".join(words[:22])
            last_stop = max(shortened.rfind("."), shortened.rfind("!"), shortened.rfind("?"))
            response = shortened[:last_stop + 1].strip() if last_stop >= 12 else shortened.rstrip(",;:") + "…"
        await asyncio.to_thread(memory.save_message, conversation_id, "user", message)
        await asyncio.to_thread(memory.save_message, conversation_id, "assistant", response)

        # Learn from the user's own words asynchronously so the reply stays responsive.
        if message.strip():
            task = asyncio.create_task(self._learn_in_background(conversation_id, message))
            self._learning_tasks.add(task)
            task.add_done_callback(self._learning_tasks.discard)
        return {"conversation_id": conversation_id, "reply": response, "provider": getattr(self.model, "provider", "ollama-local")}
