"""Context-aware emotional reading for Nandu.

This is a lightweight local-first layer: no hosted classifier, API key, or extra model call.
It estimates conversational signals, preserves a small amount of continuity, and tells the
response/personality and avatar layers how to behave. It never claims certainty about feelings.
"""
from __future__ import annotations

import re
from typing import Any

# Patterns are intentionally phrase-oriented. They are cues, not diagnoses.
_PATTERNS: dict[str, tuple[tuple[str, float], ...]] = {
    "grief": (
        (r"\b(she|he|they) (left|chose someone else|is with someone else|moved on)\b", 3.0),
        (r"\b(can't stay without him|can't stay without her|lost (the person|someone)|six years|6 years)\b", 2.2),
        (r"\b(break ?up|heartbroken|betray(ed|al)|goodbye forever|miss the person)\b", 2.5),
        (r"\b(empty|everything feels empty|life feels empty)\b", 1.8),
        (r"\b(let|letting) (her|him|them) go\b", 2.2),
        (r"\b(painful mistake|bravest thing|keeping that promise)\b", 2.2),
    ),
    "loneliness": (
        (r"\b(alone|lonely|no one to talk to|nobody understands|by myself)\b", 2.3),
        (r"\b(missing you|miss(?:ed)? you|wish you were (here|around)|wished you were (here|around)|need some company)\b", 2.2),
        (r"\b(sit with someone|just sit with|without having to explain|don't have to explain|do not have to explain)\b", 2.0),
    ),
    "sadness": (
        (r"\b(sad|hurt|crying|tears|down today|feeling low|upset|disappointed)\b", 2.0),
        (r"\b(i'm not okay|not doing okay|rough day|it hurts)\b", 2.0),
    ),
    "anxiety": (
        (r"\b(anxious|worried|scared|afraid|nervous|overthinking|panic|uncertain)\b", 2.0),
        (r"\b(what if|can't stop thinking|i'm stressed)\b", 1.2),
    ),
    "anger": (
        (r"\b(furious|pissed off|enraged|i'm angry|so angry|hate them)\b", 2.2),
    ),
    "frustration": (
        (r"\b(frustrated|annoyed|fed up|irritated|stuck|this is ridiculous|not working)\b", 2.0),
    ),
    "excitement": (
        (r"\b(so excited|can't wait|got the job|it worked|let's go)\b", 2.0),
        (r"\b(amazing|awesome|incredible|yess+|woohoo)\b", 1.4),
    ),
    "joy": (
        (r"\b(happy|great news|good news|proud of|that made my day|feeling good)\b", 1.8),
        (r"\b(thank you so much|this is perfect)\b", 1.0),
    ),
    "affection": (
        (r"\b(love you|miss(?:ed)? you|care about you|you mean a lot|good night|take care)\b", 1.8),
        (r"\b(so glad you're here|glad to talk to you)\b", 1.5),
    ),
    "playful": (
        (r"\b(lol|lmao|haha+|hehe+|just kidding|teasing|guess what|stealing all your attention|got your attention|what are you going to do about it)\b", 1.7),
        (r"😂|🤣|😜|😉", 1.0),
        (r"\b(you caught me|troublemaker|flirting with me|making me blush)\b", 1.2),
    ),
    "curiosity": (
        (r"\b(why|how does|how do|what if|explain|i wonder|curious)\b", 1.0),
    ),
    "pride": (
        (r"\b(proud of myself|proud of you|i did it|we did it|managed to|finally finished|got promoted|passed the exam)\b", 2.0),
    ),
    "gratitude": (
        (r"\b(thank you|thanks a lot|really appreciate|grateful for|appreciate you)\b", 1.5),
    ),
    "embarrassment": (
        (r"\b(embarrassed|awkward|felt stupid|humiliated|so ashamed|that was cringe)\b", 2.0),
    ),
    "boredom": (
        (r"\b(bored|nothing to do|so dull|same old|boring day)\b", 1.8),
    ),
    "confusion": (
        (r"\b(confused|don't understand|do not understand|not sure what|i'm lost|im lost)\b", 1.7),
    ),
    "surprise": (
        (r"\b(unexpected|can't believe|cannot believe|what just happened|seriously\?)\b", 1.5),
    ),
    "health_uncertainty": (
        (r"\b(blood|urine|urinary|lab|medical|health)\b.{0,100}\b(test|checkup|check-up|report|results?)\b", 2.0),
        (r"\b(results?|reports?)\b.{0,70}\b(pending|not back|not ready|yet to come|still waiting|to come)\b", 2.2),
        (r"\b(waiting for|waiting on)\b.{0,50}\b(test results?|reports?|blood work|scan results?)\b", 2.2),
    ),
}

_RESPONSE_MODE = {
    "grief": "Be steady and tender. Reflect one concrete detail the user shared; don't rush to advice. Let silence or a gentle question be okay.",
    "loneliness": "Offer warm company without implying exclusivity or dependence. Notice whether the user wants quiet company, reassurance, or a chance to talk; do not turn every lonely moment into an interview.",
    "sadness": "Acknowledge the specific hurt first. Avoid silver linings, generic reassurance, or immediately fixing it.",
    "anxiety": "Use a calm, grounding tone. Separate what is known from what is feared; offer one manageable next step only if useful.",
    "anger": "Don't tone-police. Recognize what feels unfair, then help clarify what happened or what the user wants to do.",
    "frustration": "Be practical and collaborative. Don't repeat sympathy; identify the actual obstacle and help move it forward.",
    "excitement": "Match the energy and celebrate the specific news. Be spontaneous, not formal.",
    "joy": "Share the positive moment and show genuine interest in the details.",
    "affection": "Receive affection naturally and warmly. Don't escalate into possessiveness or claims of human feelings.",
    "playful": "Be light, quick and a little cheeky. Play along when appropriate; don't turn it into therapy.",
    "curiosity": "Answer directly and explore the question. Don't add emotional filler.",
    "pride": "Celebrate the concrete effort or achievement. Let the user enjoy the win; don't immediately move to the next task.",
    "gratitude": "Receive thanks warmly and simply. Don't make the moment overly sentimental.",
    "embarrassment": "Be kind and non-judgmental. Reduce the pressure with gentle humour only if it fits; don't dismiss what felt awkward.",
    "boredom": "Bring some light energy. Offer a playful observation or interesting direction without sounding like a menu.",
    "confusion": "Slow down and clarify the confusing part in plain language. Don't pretend the user should already know.",
    "surprise": "Share the surprise and respond to the unexpected detail. Don't over-explain.",
    "health_uncertainty": "Be calm and attentive about pending health results. Acknowledge uncertainty without assuming fear or diagnosing. Do not call a check-up nerve-wracking unless the user says so. Avoid generic questions. Offer to look at the actual results together once they arrive; don't interpret results before seeing them.",
    "calm": "Use relaxed everyday conversation. Be curious when there is something worth asking; don't force a question.",
}

_AVATAR_STATE = {
    "grief": "concerned", "loneliness": "concerned", "sadness": "concerned",
    "anxiety": "concerned", "anger": "frustrated", "frustration": "frustrated",
    "excitement": "excited", "joy": "happy", "affection": "affectionate",
    "pride": "happy", "gratitude": "affectionate", "embarrassment": "thoughtful",
    "boredom": "playful", "confusion": "curious", "surprise": "excited",
    "playful": "playful", "curiosity": "curious", "health_uncertainty": "concerned", "calm": "calm",
}


def _conversation_move(text: str, emotion: str) -> tuple[str, str]:
    """Choose a conversational action, not just an emotion label."""
    value = (text or "").strip().lower()
    if re.search(r"\b(blood|urine|medical|lab)\b.{0,100}\b(test|checkup|check-up|report|results?)\b|\b(results?|reports?)\b.{0,70}\b(pending|not back|not ready|yet to come|still waiting|to come)\b", value):
        return ("health_waiting_support", "Respond calmly to pending health results. Don't assume panic, don't use generic therapy language, and don't ask a stock question. Offer to review the actual report together when it arrives.")
    # A teasing question is still a playful bid for connection, not a request for analysis.
    if re.search(r"\b(stealing all your attention|got your attention|what are you going to do about it|troublemaker|making you blush)\b", value):
        return ("playful_tease", "Recognise the teasing/flirtatious bid. Tease back naturally in one short, specific line. Do not explain the social situation, redirect to the user's day, or turn it into emotional support. Vary the wording and angle from recent replies.")
    if re.search(r"\b(priyanka|promise|promised)\b", value) and re.search(r"\b(let|letting) (her|him|them) go\b|\b(bravest|painful mistake|was it|was i right|right to keep|keep my promise|did i do the right thing|what happened between)\b", value):
        return ("relationship_reflection", "This is a memory-backed question about a meaningful relationship. Use retrieved transcript evidence to answer the actual question, name the remembered promise and relevant context, and reflect on the user's mixed feelings. Never replace recall with generic encouragement.")
    if re.search(r"\b(wish(ed)? you were (here|around)|sit with someone|without having to explain|just sit with)\b", value):
        return ("quiet_company", "Recognize the wish for calm company without demanding explanations. Respond to the exact need, make room for messy or incomplete thoughts, and do not ask a stock question.")
    if re.search(r"\b(love you|luv u|miss(?:ed)? you|care about you)\b", value):
        return ("reciprocate_affection", "Receive affection warmly and briefly. Do not analyse it, echo it mechanically, or turn it into a support question.")
    if re.search(r"\b(guess what|you know what|listen to this)\b|😂|🤣", value):
        return ("play_along", "Show curiosity or playfulness. Invite the reveal naturally; do not classify the user's mood.")
    if re.search(r"\b(just|nah|no|nope),?\s+(had|having|feel|felt|am|was|wanted)", value):
        return ("accept_and_follow", "Accept the clarification. Do not ask again what caused the feeling; gently move with what the user actually said.")
    if re.search(r"\b(rough day|exhausted|exhausting day|tiring day|long day|worn out|drained)\b", value):
        return ("comfort_without_interview", "Offer one warm, specific, low-pressure response. Do not automatically ask what happened or offer a list of help.")
    if value.endswith("?") or re.search(r"\b(what|why|when|where|who|how|can you|could you|do you)\b", value):
        return ("answer_or_explore", "Answer the actual question first. Ask a follow-up only if needed to answer well.")
    if emotion == "pride":
        return ("celebrate", "Celebrate the user's specific effort or win before asking about what comes next.")
    if emotion == "gratitude":
        return ("receive_gratitude", "Accept the thanks warmly and naturally; don't overdo the affection.")
    if emotion == "embarrassment":
        return ("reassure_gently", "Respond without judgement. Use gentle humour only if the user seems open to it.")
    if emotion == "boredom":
        return ("spark_playfulness", "Bring some light energy or an interesting thought; don't offer a robotic list of activities.")
    if emotion == "confusion":
        return ("clarify", "Explain simply and patiently, one point at a time.")
    if emotion == "surprise":
        return ("share_surprise", "React to the surprising detail before explaining anything.")
    if emotion == "playful":
        return ("play_along", "Keep it light, concise and playful. Do not turn this into emotional support.")
    if emotion == "affection":
        return ("reciprocate_affection", "Respond warmly and naturally without overdoing it.")
    if emotion in {"grief", "sadness", "loneliness", "anxiety"}:
        return ("comfort_and_listen", "Acknowledge the specific detail, offer warmth, and leave room for the user. A question is optional.")
    return ("natural_chat", "Continue like a familiar companion. Avoid canned empathy and unnecessary questions.")


class EmotionEngine:
    """A conservative, explainable emotion reader with per-conversation continuity."""

    def __init__(self) -> None:
        self._last: dict[str, dict[str, Any]] = {}

    def analyze(self, conversation_id: str, message: str, history: list[dict] | None = None) -> dict[str, Any]:
        text = (message or "").strip().lower()
        scores: dict[str, float] = {name: 0.0 for name in _PATTERNS}
        matched: list[str] = []

        # Explicit negation/correction should suppress a keyword-only reading.
        explicit_neutral = bool(re.search(
            r"\b(i'm|i am) not (sad|angry|upset|lonely|worried|anxious)\b|"
            r"\bnot (sad|angry|upset|lonely|worried|anxious), just\b", text
        ))

        if not explicit_neutral:
            for emotion, patterns in _PATTERNS.items():
                for pattern, weight in patterns:
                    if re.search(pattern, text, flags=re.IGNORECASE):
                        scores[emotion] += weight
                        matched.append(emotion)
            # Intensifiers increase strength without changing the inferred category.
            if re.search(r"\b(really|so|extremely|absolutely|deeply|very)\b|!{2,}", text):
                scores = {key: value * 1.15 for key, value in scores.items()}

        # History can resolve continuity, but never outweighs what the user says now.
        previous = self._last.get(conversation_id, {})
        ranked = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        state, score = ranked[0] if ranked else ("calm", 0.0)

        if explicit_neutral or score < 1.0:
            state, intensity, confidence = "calm", 0.18, 0.45
        else:
            # A higher threshold keeps ambiguous words from being treated as certainty.
            confidence = min(0.95, 0.42 + score * 0.12)
            intensity = min(1.0, 0.28 + score * 0.14)
            if score < 1.5:
                confidence = min(confidence, 0.62)

        # If the current message is emotionally ambiguous, retain a faint trace of the
        # prior state, not its full intensity. Never carry grief into every later turn.
        if state == "calm" and previous.get("state") not in (None, "calm") and not explicit_neutral:
            prior = previous["state"]
            prior_intensity = float(previous.get("intensity", 0.0)) * 0.42
            if prior_intensity >= 0.28:
                state, intensity, confidence = prior, prior_intensity, min(0.6, float(previous.get("confidence", 0.5)) * 0.75)

        conversation_move, move_guidance = _conversation_move(text, state)

        # Carry relationship context into short follow-ups such as "Was that right or wrong?"
        # The current message may omit names because both people already know the subject.
        history_text = " ".join(
            str(item.get("content", "")) for item in (history or [])
        ).lower()
        has_promise_context = (
            "priyanka" in history_text
            and "promise" in history_text
            and re.search(r"\b(let|letting) (her|him|them) go\b", history_text)
        )
        if has_promise_context:
            if re.search(
                r"\b(was (?:my )?(?:that )?decision right or wrong|right or wrong|"
                r"was i right|did i do the right thing)\b",
                text,
            ):
                conversation_move = "relationship_reflection"
                move_guidance = (
                    "This is a direct follow-up about the decision to keep the promise. "
                    "Answer whether it was right or wrong plainly, using the known context; "
                    "do not retreat into vague statements about how personal the decision was."
                )
            elif re.search(
                r"\b(move on|she shows up|she keeps showing up|"
                r"don't know what i want|do not know what i want|totally confused)\b",
                text,
            ):
                conversation_move = "relationship_ambivalence"
                move_guidance = (
                    "The user is struggling to move on after the relationship and promise. "
                    "Acknowledge the push-pull without judging or rushing them. "
                    "Do not turn this into a generic therapy interview."
                )

        reading = {
            "state": state,
            "conversation_move": conversation_move,
            "move_guidance": move_guidance,
            "intensity": round(float(intensity), 2),
            "confidence": round(float(confidence), 2),
            "avatar_state": _AVATAR_STATE.get(state, "calm"),
            "response_mode": _RESPONSE_MODE.get(state, _RESPONSE_MODE["calm"]),
            "evidence": sorted(set(matched)),
        }
        self._last[conversation_id] = reading
        return reading
