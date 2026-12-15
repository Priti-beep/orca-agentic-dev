import unittest

from app.companion import _reply_similarity, _response_token_budget
from app.emotion_engine import EmotionEngine


class ConversationalVarietyTests(unittest.TestCase):
    def test_teasing_attention_bid_is_not_classified_as_generic_question(self):
        message = "I'm stealing all your attention today. What are you going to do about it? ❤️"
        reading = EmotionEngine().analyze("test", message, [])
        self.assertEqual(reading["state"], "playful")
        self.assertEqual(reading["conversation_move"], "playful_tease")

    def test_playful_teasing_uses_a_short_adaptive_budget(self):
        message = "I'm stealing all your attention today. What are you going to do about it? ❤️"
        reading = EmotionEngine().analyze("test", message, [])
        self.assertEqual(_response_token_budget(message, reading), 80)

    def test_recent_reply_similarity_detects_reused_response(self):
        previous = "You know, sometimes when we're wrapped up in sharing our feelings, everyone else feels overshadowed too."
        self.assertGreaterEqual(_reply_similarity(previous, [previous]), 0.99)

    def test_distinct_reply_is_not_flagged_as_repetition(self):
        previous = "You know, sometimes when we're wrapped up in sharing our feelings, everyone else feels overshadowed too."
        current = "Caught me 😂 Fine, you get VIP access to my attention today. What's the mischief?"
        self.assertLess(_reply_similarity(current, [previous]), 0.76)


if __name__ == "__main__":
    unittest.main()
