"""Local, context-aware expression selection for ORCA's silent Discord avatar."""
import logging
import re

logger = logging.getLogger("orca.emotion")

EXPRESSIONS = {"curious", "happy", "thoughtful"}


async def classify_expression(model, conversation_context: str, user_message: str, reply: str) -> str:
    """Choose ORCA's visual reaction from the recent exchange using the configured local model.

    This classifies the expression ORCA should display, not the user's mental health
    or a definitive claim about how the user feels.
    """
    prompt = f"""Choose the best silent facial-expression animation for ORCA to accompany her reply.
Use the recent conversation and latest exchange together. Reflect the conversational
moment, not just isolated keywords. Be gentle with serious or vulnerable topics.
Return exactly one lowercase label from: curious, happy, thoughtful.
- curious: questions, discovery, playful curiosity, brainstorming
- happy: celebration, humor, warm/playful exchange, good news
- thoughtful: serious, emotional, supportive, reflective, calm, or neutral moments

Recent context:
{conversation_context[-5000:]}

Latest user message:
{user_message[:1500]}

ORCA's reply:
{reply[:1500]}

Expression label:"""
    try:
        result = (await model.generate([{"role": "user", "content": prompt}], temperature=0.1)).strip().lower()
        match = re.search(r"\b(curious|happy|thoughtful)\b", result)
        if match:
            return match.group(1)
        logger.warning("Expression classifier returned an unknown label: %r", result[:120])
    except Exception:
        logger.exception("Expression classification failed; using thoughtful fallback")
    return "thoughtful"
