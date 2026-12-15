import unittest

from app.emotion_engine import EmotionEngine
from app.companion import _clean_companion_addressing


class EmotionEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = EmotionEngine()

    def test_grief_is_detected_from_contextual_phrase(self):
        result = self.engine.analyze(
            "test", "After six years she left because she loves someone else. Everything feels empty."
        )
        self.assertEqual(result["state"], "grief")
        self.assertEqual(result["avatar_state"], "concerned")

    def test_playful_message_is_not_treated_as_distress(self):
        result = self.engine.analyze("test", "Guess what 😂")
        self.assertEqual(result["state"], "playful")

    def test_explicit_correction_suppresses_keyword(self):
        result = self.engine.analyze("test", "I'm not sad, just tired.")
        self.assertEqual(result["state"], "calm")

    def test_emotion_fades_in_neutral_followup(self):
        self.engine.analyze("test", "I feel lonely tonight.")
        result = self.engine.analyze("test", "Anyway, what time is it?")
        self.assertLess(result["intensity"], 0.6)

    def test_affection_uses_reciprocation_move(self):
        result = self.engine.analyze("test", "Love you baccha")
        self.assertEqual(result["conversation_move"], "reciprocate_affection")

    def test_rough_day_avoids_support_interview(self):
        result = self.engine.analyze("test", "I had a really exhausting day today")
        self.assertEqual(result["conversation_move"], "comfort_without_interview")

    def test_playful_message_invites_play_along(self):
        result = self.engine.analyze("test", "Guess what 😂")
        self.assertEqual(result["conversation_move"], "play_along")

    def test_user_clarification_is_accepted(self):
        result = self.engine.analyze("test", "Nah, just had a rough day")
        self.assertEqual(result["conversation_move"], "accept_and_follow")

    def test_addressing_cleanup_removes_name_and_greeting(self):
        self.assertEqual(
            _clean_companion_addressing("Oh Priti, that sounds exhausting."),
            "that sounds exhausting."
        )


if __name__ == "__main__":
    unittest.main()
