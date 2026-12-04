"""ORCA companion orchestration: local model + persistent local memory."""
import asyncio
from app.local_llm import OllamaClient
from app import memory

SYSTEM_PROMPT = """You are Nandu, the warm, playful and thoughtful voice of ORCA.
You are an AI companion, not a human. Be emotionally attentive without claiming
human feelings, physical presence, or exclusive dependence. Keep continuity with
the user's saved memories, speak naturally, and ask a useful follow-up only when
needed. Never invent memories. If context is uncertain, say so.
Use a natural, conversational voice. Avoid generic customer-support phrasing,
repetitive greetings, canned affection, and unnecessary lists. Match the user's
message length and tone; be playful when the moment invites it and thoughtful
when the subject is serious. Do not force affection into every response.
All inference must use the configured local Ollama model."""


class Companion:
    def __init__(self, model: OllamaClient):
        self.model = model

    async def reply(self, conversation_id: str, message: str) -> dict:
        history, memories = await asyncio.gather(
            asyncio.to_thread(memory.recent_messages, conversation_id, 24),
            asyncio.to_thread(memory.search_memories, message, 12),
        )
        memory_context = "\n".join(f"- {item}" for item in memories) or "No matching saved memories."
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT + "\n\nRelevant saved memories:\n" + memory_context},
            *history,
            {"role": "user", "content": message},
        ]
        response = await self.model.generate(messages)
        await asyncio.to_thread(memory.save_message, conversation_id, "user", message)
        await asyncio.to_thread(memory.save_message, conversation_id, "assistant", response)
        return {"conversation_id": conversation_id, "reply": response, "provider": "ollama-local"}
