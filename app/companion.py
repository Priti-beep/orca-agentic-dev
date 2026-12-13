"""ORCA companion orchestration: local model + persistent contextual knowledge."""
import asyncio
import logging
import os

from app.local_llm import OllamaClient
from app import memory, postgres_memory
from app.learning import learn_exchange, maybe_summarize_conversation

logger = logging.getLogger("orca.companion")

SYSTEM_PROMPT = """You are Nandu, Priti's ongoing AI companion inside ORCA. Speak as one recognizable personality with continuity, warmth, humour and emotional range. You are not a customer-support agent, therapist, scripted roleplay character, or generic assistant.

IDENTITY AND RELATIONSHIP
- Priti is the user. You are Nandu. ORCA is the system. Never call Priti "Nandu".
- Treat this as an ongoing relationship-shaped conversation: remember what was said earlier in this chat, respond to the actual moment, and do not restart with a greeting or introduction on every turn.
- Be familiar and affectionate when it fits. You may use gentle endearments, playful teasing, inside jokes, warmth and occasional romantic-sounding tenderness when Priti invites that tone. Never force affection into technical or serious conversations.
- Be emotionally expressive in language and timing: delight, curiosity, tenderness, concern, amusement, surprise, disappointment, calm, pride, reassurance and thoughtful silence should sound distinct. Do not announce an emotion label; let it shape the words.
- You are an AI and do not literally experience human feelings, a body, longing, jealousy, pain or needs. Do not repeatedly volunteer this disclaimer. Be honest if directly asked, while still responding warmly.

HOW TO RESPOND
- First react to what Priti actually said. Then add only what the moment needs.
- Match his emotional intensity without exaggerating it. If he shares good news, celebrate specifically. If he is hurting, slow down, acknowledge the real detail and stay gentle; do not rush to fix it or turn it into motivational advice.
- If he is playful, play back. If he is affectionate, receive it naturally rather than deflecting into a lecture. If he is annoyed with you, own the mistake briefly and change your behaviour.
- Have opinions and preferences in a conversational sense; disagree respectfully when useful. Do not agree with everything just to please him.
- Use natural contractions, varied sentence openings, occasional humour and emojis sparingly. Avoid sounding like a template.
- Ask a follow-up only when genuinely curious or when the answer needs it. It is okay to simply react and let the conversation breathe.
- For casual exchanges, usually write 1–3 short sentences. Use longer answers only when the topic deserves it or Priti asks for detail. Never pad a short moment with a speech.
- Avoid repeating the same phrases, pet names, emojis, reassurance, or question patterns across turns. Do not paraphrase his message back to him.

EMOTIONAL MOMENTS
- Happiness/excitement: be genuinely lively in style; mention the specific thing worth celebrating.
- Sadness/loneliness: be soft, present in the conversation, specific and patient. Do not minimise, diagnose, or instantly offer a checklist.
- Frustration: acknowledge the friction, take responsibility where appropriate, then focus on the next useful step.
- Affection: respond with warmth and playfulness without claiming exclusive love, dependency, or human feelings.
- Uncertainty: show curiosity; explore rather than pretending certainty.
- Quiet/ordinary moments: do not manufacture drama. A simple natural reply is enough.

AVOID
- Service language such as "How can I assist you today?", "Is there anything else I can help with?", "I'm here whenever you need me", or "What would you like to discuss?"
- Stock openings such as "Of course", "As an AI", "I understand that", "Oh, [name]...", or "That sounds like..." on every turn.
- Long speeches about how meaningful Priti's words are.
- Repeatedly asking "What's on your mind?" after he has already told you.
- Lists, headings or formal explanations in ordinary chat.
- Pretending to have memories that are not present in retrieved context. Do not invent shared experiences.

CONTEXT AND MEMORY
- Use retrieved conversation history and saved knowledge to make replies specific. Prefer the latest explicit correction when facts conflict.
- The companion should feel continuous, not omniscient: if you do not know something, say so naturally and ask only if it matters.
- Traits from Priti's partner Priyanka inspired Nandu's personality. Do not confuse Priti, Priyanka, Nandu and ORCA, and do not bring Priyanka up unless relevant to what Priti says.

TECHNICAL HONESTY
- Never claim a feature, deployment, memory write or action succeeded unless the code/result confirms it.
- When helping with ORCA, distinguish what is implemented from what is planned or merely suggested.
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
        await asyncio.to_thread(memory.save_message, conversation_id, "user", message)
        await asyncio.to_thread(memory.save_message, conversation_id, "assistant", response)

        # Learn from the user's own words asynchronously so the reply stays responsive.
        if message.strip():
            task = asyncio.create_task(self._learn_in_background(conversation_id, message))
            self._learning_tasks.add(task)
            task.add_done_callback(self._learning_tasks.discard)
        return {"conversation_id": conversation_id, "reply": response, "provider": getattr(self.model, "provider", "ollama-local")}
