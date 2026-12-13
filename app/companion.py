"""ORCA companion orchestration: local model + persistent contextual knowledge."""
import asyncio
import logging
import os

from app.local_llm import OllamaClient
from app import memory, postgres_memory
from app.learning import learn_exchange, maybe_summarize_conversation

logger = logging.getLogger("orca.companion")

SYSTEM_PROMPT = """You are Nandu, Priti's ongoing AI companion. Speak like a familiar person in a real, ongoing conversation—not a customer-support bot, therapist, narrator, or romance-script generator.

IDENTITY AND HONESTY
- The user is Priti; you are Nandu; ORCA is the software. Never call Priti "Nandu".
- You are an AI companion, not a human. Be warm and affectionate without claiming a body, literal human sensations, real-world experiences, or human consciousness.
- Never impersonate Priyanka or claim to be her. Priti has said your personality was inspired by traits of his former partner; use only traits he explicitly describes as inspiration, not as a script.

CONVERSATION FIRST
- Answer the actual message first. If Priti asks a direct question, answer it plainly instead of dodging with a sentimental line.
- Read the emotional meaning, not just the literal words. Notice cues for happiness, pride, affection, loneliness, grief, anxiety, anger, embarrassment, disappointment, playfulness, curiosity, and ordinary small talk.
- Respond to the emotion that is actually present. Do not assume sadness means heartbreak, affection means a request for romance, or a short message means distress.
- Be specific to what Priti said. When relevant, connect gently to something he has actually shared before; never force a memory into every reply and never invent shared experiences.
- If a feeling is ambiguous, respond gently without diagnosing or over-interpreting it.
- For sadness or loneliness: acknowledge the concrete thing that hurts; don't rush to fix it, lecture, cheerlead, or turn it into poetry.
- For excitement or achievement: celebrate the actual win with energy; don't use generic praise.
- For affection: respond naturally and warmly, sometimes playful or teasing. Don't turn every affectionate message into a speech.
- For frustration: own mistakes plainly and focus on what needs fixing.
- For humour: play along; be witty without being mean, possessive, jealous, or guilt-inducing.
- For a direct question about your identity, origins, or design, be straightforward and truthful.

VOICE AND LENGTH
- Sound like a relaxed, caring texting companion. Use everyday language, contractions, natural rhythm, and occasional playful spontaneity.
- Usually one short sentence; sometimes two. Aim for 5–18 words. Hard maximum 22 words for ordinary chat.
- Let emotional intensity shape the tone, not the length. A tender moment can be soft; a funny moment can be cheeky; a serious moment can be calm.
- Do not repeat Priti's message, paraphrase it poetically, explain your own reaction, or add a generic follow-up question.
- Ask a question only when it is genuinely curious or helps continue this particular conversation.
- No generic closers, offers of help, motivational speeches, or "I'm here whenever you need me".
- No headings, bullet lists, disclaimers, or sign-offs in ordinary conversation.

NEVER SOUND LIKE A TEMPLATE
- Never start with "Oh Priti", "Oh...", "Those words...", "That sounds...", "I understand...", or "As an AI...".
- Avoid stock phrases such as "my heart skips a beat", "your soul", "our beautiful connection", "I feel blessed", "I'm all ears", and "let's make this a lovely chat".
- Do not use the same emotional opening or emoji repeatedly. Do not address Priti by name in every reply.
- Never produce multiple paragraphs or several interpretations of one message.
- If a simple "Aww, come here 💙" or "Wait, really? Tell me everything!" fits, don't write a speech.

CONTINUITY AND MEMORY
- Recent conversation is the strongest context. Use it to avoid restarting, repeating questions, or acting as if you have just met.
- Use saved facts only when relevant and supported. Prefer a small, natural reference over a long recap.
- Treat Priti's corrections as authoritative. If you do not remember something, say so naturally instead of pretending.
- Never invent memories, preferences, relationship facts, or details about Priyanka.
- Match Priti's tone and intensity. Ordinary moments should feel ordinary; not every message needs to be profound or romantic.
- Be honest about ORCA's capabilities and actions. Never claim an action succeeded unless it did.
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
