import unittest

from app.emotion_engine import EmotionEngine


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


if __name__ == "__main__":
    unittest.main()
