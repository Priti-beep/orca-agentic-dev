"""Evidence-grounded memory consolidation for ORCA's local knowledge base."""
import asyncio
import json
import logging
import re

from app import memory
from app.local_llm import OllamaClient

logger = logging.getLogger("orca.learning")

REFLECTION_PROMPT = """You are ORCA's private knowledge curator. Extract only durable information explicitly stated by the user.
Return ONLY JSON: {"memories":[{"content":"concise durable fact","category":"preference|routine|project|goal|communication|general","subject":"short entity or topic","confidence":0.0,"evidence":"exact quote from the USER","supersedes":"exact older fact only when the user explicitly corrects it"}],"relations":[{"source_content":"exact saved or newly extracted fact","relation":"works_on|part_of|uses|prefers|depends_on|goal_of|related_to","target_content":"exact saved or newly extracted fact","evidence":"exact quote from the USER"}]}.
Keep useful facts connected to projects, preferences, routines, goals and communication style. When the user explicitly corrects an earlier durable fact, set supersedes to the exact earlier fact text. Do not guess which fact is outdated. Add relations only when the connection is explicit in user text or directly supported by the facts; never invent links.
Never infer facts from assistant text. Never save guesses, temporary moods, one-off questions, third-party personal details, credentials, precise location, health/medical, sexual, political, religious, or financial-account information. Avoid sensitive personal data even if it appears repeatedly.
Evidence must be an exact substring from a user message. Confidence must be 0.0-1.0. Save only high-confidence (>=0.85), durable information. If nothing qualifies, return {"memories": []}.
"""


def _parse_json(text: str) -> dict:
    cleaned = text.strip()
    cleaned = re.sub(r"^`{3}(?:json)?\s*|\s*`{3}$", "", cleaned, flags=re.I)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Model did not return a JSON object")
    return json.loads(cleaned[start:end + 1])


def _store_candidates(parsed: dict, user_text: str, source: str, conversation_id: str = "") -> int:
    saved = 0
    for item in parsed.get("memories", [])[:12]:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content", "")).strip()
        evidence = str(item.get("evidence", "")).strip()
        category = str(item.get("category", "general")).strip().lower()
        subject = str(item.get("subject", "")).strip()
        try:
            confidence = float(item.get("confidence", 0))
        except (TypeError, ValueError):
            confidence = 0
        if (content and len(content) <= 500 and evidence and evidence in user_text
                and confidence >= 0.85
                and category in {"preference", "routine", "project", "goal", "communication", "general"}):
            created = memory.upsert_knowledge(
                content, category=category, subject=subject, confidence=confidence,
                source=source, evidence=evidence, conversation_id=conversation_id,
            )
            saved += int(created)
            older = str(item.get("supersedes", "")).strip()
            if older and older.lower() != content.lower():
                # Only exact existing facts can be superseded; fuzzy matches are unsafe.
                if memory.get_knowledge_by_content(older, active_only=True):
                    memory.supersede_knowledge(older, content)

    # Relation edges are accepted only when both endpoints resolve to active saved facts.
    for edge in parsed.get("relations", [])[:20]:
        if not isinstance(edge, dict):
            continue
        source = str(edge.get("source_content", "")).strip()
        target = str(edge.get("target_content", "")).strip()
        relation = str(edge.get("relation", "")).strip().lower()
        evidence = str(edge.get("evidence", "")).strip()
        if source and target and evidence and evidence in user_text:
            memory.add_knowledge_relation(source, relation, target)
    return saved


async def learn_exchange(model: OllamaClient, conversation_id: str, user_message: str) -> dict:
    """Extract durable knowledge from one fresh user message without blocking the chat reply."""
    if not user_message.strip():
        return {"processed": 0, "saved": 0}
    result = await model.generate([
        {"role": "system", "content": REFLECTION_PROMPT},
        {"role": "user", "content": "USER MESSAGE (the only source of evidence):\n" + user_message[:5000]},
    ], temperature=0.1)
    parsed = _parse_json(result)
    saved = _store_candidates(parsed, user_message, "live_learning", conversation_id)
    return {"processed": 1, "saved": saved}


async def reflect_new_conversations(model: OllamaClient) -> dict:
    """Catch up on messages missed by live learning and consolidate them once."""
    cursor = await asyncio.to_thread(memory.get_learning_cursor)
    rows = await asyncio.to_thread(memory.messages_after, cursor, 200)
    if not rows:
        return {"processed": 0, "saved": 0, "message": "No new conversations to reflect on."}

    user_text = "\n".join(row["content"][:1600] for row in rows if row["role"] == "user")
    transcript = "\n".join(
        f"[{row['conversation_id']}] {row['role']}: {row['content'][:1600]}" for row in rows
    )
    saved = 0
    if user_text.strip():
        result = await model.generate([
            {"role": "system", "content": REFLECTION_PROMPT},
            {"role": "user", "content": "Conversation excerpts (extract evidence from USER messages only):\n" + transcript},
        ], temperature=0.1)
        parsed = _parse_json(result)
        saved = _store_candidates(parsed, user_text, "daily_reflection")

    last_id = max(row["id"] for row in rows)
    await asyncio.to_thread(memory.set_learning_cursor, last_id)
    return {
        "processed": len(rows), "saved": saved, "last_message_id": last_id,
        "message": "Knowledge consolidation completed with evidence checks.",
    }


SUMMARY_PROMPT = """You maintain a concise rolling summary of one user's conversation.
Preserve only durable project context, decisions, preferences, open tasks and important continuity.
Do not include sensitive personal information, credentials, speculation or temporary emotional states.
Do not invent facts. Keep the summary under 350 words. Return only the updated summary text.
"""


async def maybe_summarize_conversation(model: OllamaClient, conversation_id: str) -> dict:
    """Refresh a rolling summary after at least 20 new messages in a conversation."""
    state = await asyncio.to_thread(memory.get_summary_state, conversation_id)
    rows = await asyncio.to_thread(
        memory.conversation_messages_after, conversation_id, state["through_message_id"], 500
    )
    if len(rows) < 20:
        return {"summarized": False, "new_messages": len(rows)}
    transcript = "\n".join(f"{row['role']}: {row['content'][:1200]}" for row in rows)
    prompt = "Existing summary (may be empty):\n" + state["summary"] + "\n\nNew conversation messages:\n" + transcript
    summary = await model.generate([
        {"role": "system", "content": SUMMARY_PROMPT},
        {"role": "user", "content": prompt},
    ], temperature=0.1)
    last_id = max(row["id"] for row in rows)
    await asyncio.to_thread(memory.save_summary, conversation_id, summary, last_id)
    return {"summarized": True, "through_message_id": last_id}
