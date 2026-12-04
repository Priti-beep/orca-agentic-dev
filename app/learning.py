"""Conservative daily reflection: turn repeated, explicit chat patterns into local memories."""
import json
import re
from app import memory
from app.local_llm import OllamaClient


REFLECTION_PROMPT = """You are ORCA's private memory curator.
Review the supplied conversation excerpts and return ONLY valid JSON:
{"memories":[{"content":"short durable fact or preference","confidence":0.0,"evidence":"short exact supporting quote"}]}

Save only stable preferences, communication preferences, ongoing projects, recurring routines,
or facts the user explicitly stated or corrected. Prefer repeated evidence. Do not infer
personality or emotional state from one message. Do not save health/medical, sexual, political,
religious, financial-account, credential, location-precise, or other sensitive personal data.
Do not save temporary moods, guesses, third-party secrets, or information the user merely asked
about. Keep each memory concise and useful for future replies. Confidence must be 0.0-1.0.
If there is no reliable memory, return {"memories": []}.
"""


def _parse_json(text: str) -> dict:
    cleaned = text.strip()
    cleaned = re.sub(r"^\x60{3}(?:json)?\s*|\s*\x60{3}$", "", cleaned, flags=re.I)
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Model did not return a JSON object")
    return json.loads(cleaned[start:end + 1])


async def reflect_new_conversations(model: OllamaClient) -> dict:
    """Process unseen messages once, store only high-confidence, evidenced memories."""
    cursor = await __import__("asyncio").to_thread(memory.get_learning_cursor)
    rows = await __import__("asyncio").to_thread(memory.messages_after, cursor, 200)
    if not rows:
        return {"processed": 0, "saved": 0, "message": "No new conversations to reflect on."}

    transcript = "\n".join(
        f"[{row['conversation_id']}] {row['role']}: {row['content'][:1600]}"
        for row in rows
    )
    result = await model.generate([
        {"role": "system", "content": REFLECTION_PROMPT},
        {"role": "user", "content": "Conversation excerpts:\n" + transcript},
    ], temperature=0.1)
    parsed = _parse_json(result)
    candidates = parsed.get("memories", [])
    saved = 0
    evidence_text = "\n".join(row["content"].lower() for row in rows)

    for item in candidates[:12]:
        if not isinstance(item, dict):
            continue
        content = str(item.get("content", "")).strip()
        evidence = str(item.get("evidence", "")).strip()
        try:
            confidence = float(item.get("confidence", 0))
        except (TypeError, ValueError):
            confidence = 0
        if (
            content
            and len(content) <= 240
            and evidence
            and evidence.lower() in evidence_text
            and confidence >= 0.85
        ):
            created = await __import__("asyncio").to_thread(
                memory.save_memory, content, "daily_reflection"
            )
            saved += int(created)

    last_id = max(row["id"] for row in rows)
    await __import__("asyncio").to_thread(memory.set_learning_cursor, last_id)
    return {
        "processed": len(rows),
        "saved": saved,
        "last_message_id": last_id,
        "message": "Daily reflection completed. Only high-confidence memories with quoted evidence were saved.",
    }
