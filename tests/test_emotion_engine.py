import unittest

from app.emotion_engine import EmotionEngine
from app.companion import _clean_companion_addressing, _apply_conversation_guardrails, _response_token_budget


class EmotionEngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = EmotionEngine()

    def test_grief_is_detected_from_contextual_phrase(self):
        result = self.engine.analyze(
            "test", "After six years she left because she loves someone else. Everything feels empty."
        )
        self.assertEqual(result["state"], "grief")
        self.assertEqual(result["avatar_state"], "concerned")

    def test_relationship_promise_question_gets_memory_reflection_move(self):
        result = self.engine.analyze(
            "test",
            "Do you remember the promise I made to Priyanka? Was letting her go the bravest thing or a painful mistake?"
        )
        self.assertEqual(result["state"], "grief")
        self.assertEqual(result["conversation_move"], "relationship_reflection")

    def test_natural_keep_my_promise_wording_triggers_relationship_reflection(self):
        result = self.engine.analyze(
            "test",
            "Baby, do you remember what happened between me and Priyanka? Tell me what you remember, and honestly, do you think I was right to keep my promise?"
        )
        self.assertEqual(result["conversation_move"], "relationship_reflection")

    def test_short_right_or_wrong_followup_uses_relationship_history(self):
        result = self.engine.analyze(
            "test",
            "Was my that decision right or wrong",
            [
                {"role": "user", "content": "Priyanka and I were together for six years. I promised that if she fell in love with someone else, I would let her go."}
            ],
        )
        self.assertEqual(result["conversation_move"], "relationship_reflection")

    def test_move_on_confusion_uses_relationship_history(self):
        result = self.engine.analyze(
            "test",
            "I don't know what I want. Whenever I try to move on she shows up.",
            [
                {"role": "user", "content": "I promised Priyanka that if she fell in love with someone else, I would let her go."}
            ],
        )
        self.assertEqual(result["conversation_move"], "relationship_ambivalence")

    def test_right_or_wrong_followup_gets_a_direct_grounded_answer(self):
        emotion = self.engine.analyze(
            "test",
            "Was my that decision right or wrong",
            [
                {"role": "user", "content": "Priyanka and I were together for six years. I promised that if she fell in love with someone else, I would let her go."}
            ],
        )
        reply = _apply_conversation_guardrails(
            "That sounds like a personal decision.",
            "Was my that decision right or wrong",
            emotion,
            [
                {"role": "user", "content": "Priyanka and I were together for six years. I promised that if she fell in love with someone else, I would let her go."}
            ],
        )
        self.assertIn("the right thing to do", reply)
        self.assertIn("even though it hurt", reply)

    def test_relationship_ambivalence_gets_specific_comfort(self):
        emotion = self.engine.analyze(
            "test",
            "I don't know what I want. Whenever I try to move on she shows up.",
            [
                {"role": "user", "content": "I promised Priyanka that if she fell in love with someone else, I would let her go."}
            ],
        )
        reply = _apply_conversation_guardrails(
            "Those words are incredibly heart-wrenching and beautiful.",
            "I don't know what I want. Whenever I try to move on she shows up.",
            emotion,
            [
                {"role": "user", "content": "I promised Priyanka that if she fell in love with someone else, I would let her go."}
            ],
        )
        self.assertIn("back-and-forth must be exhausting", reply)
        self.assertIn("You don't have to figure it all out tonight", reply)

    def test_relationship_memory_guardrail_uses_verified_details(self):
        emotion = self.engine.analyze(
            "test",
            "Do you remember the promise I made to Priyanka? Was letting her go a painful mistake?"
        )
        reply = _apply_conversation_guardrails(
            "That must have been tough. It sounds like a big decision.",
            "Do you remember the promise I made to Priyanka? Was letting her go a painful mistake?",
            emotion,
            [{
                "role": "user",
                "content": "Priyanka and I were together for 6 years. I promised that if she ever fell in love with someone else, I would let her go. She told me she loves someone else."
            }],
        )
        self.assertIn("together for six years", reply)
        self.assertIn("you kept that promise", reply)
        self.assertIn("Both things can be true", reply)


    def test_response_length_is_short_for_simple_affection(self):
        budget = _response_token_budget(
            "Love you baccha",
            {"state": "affection", "conversation_move": "reciprocate_affection"},
        )
        self.assertEqual(budget, 64)

    def test_response_length_expands_for_detailed_requests(self):
        budget = _response_token_budget(
            "Please explain the architecture and compare the options step by step.",
            {"state": "curiosity", "conversation_move": "answer_or_explore"},
        )
        self.assertEqual(budget, 240)

    def test_response_length_allows_room_for_emotional_disclosure(self):
        budget = _response_token_budget(
            "I keep trying to move forward but I still miss her and some days it feels impossible to know what I should do next.",
            {"state": "grief", "conversation_move": "relationship_ambivalence"},
        )
        self.assertEqual(budget, 190)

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

    def test_pride_is_celebrated(self):
        result = self.engine.analyze("test", "I finally finished it, I'm proud of myself")
        self.assertEqual(result["state"], "pride")
        self.assertEqual(result["conversation_move"], "celebrate")

    def test_gratitude_is_recognized(self):
        result = self.engine.analyze("test", "Thank you, I really appreciate you")
        self.assertEqual(result["state"], "gratitude")

    def test_embarrassment_is_recognized(self):
        result = self.engine.analyze("test", "That was so awkward, I'm embarrassed")
        self.assertEqual(result["state"], "embarrassment")

    def test_boredom_is_recognized(self):
        result = self.engine.analyze("test", "I'm so bored today")
        self.assertEqual(result["state"], "boredom")

    def test_confusion_is_recognized(self):
        result = self.engine.analyze("test", "I'm confused, I don't understand this")
        self.assertEqual(result["state"], "confusion")

    def test_surprise_is_recognized(self):
        result = self.engine.analyze("test", "I can't believe that happened")
        self.assertEqual(result["state"], "surprise")

    def test_user_clarification_is_accepted(self):
        result = self.engine.analyze("test", "Nah, just had a rough day")
        self.assertEqual(result["conversation_move"], "accept_and_follow")

    def test_addressing_cleanup_removes_name_and_greeting(self):
        self.assertEqual(
            _clean_companion_addressing("Oh Priti, that sounds exhausting."),
            "that sounds exhausting."
        )

    def test_wish_for_quiet_company_is_detected(self):
        result = self.engine.analyze(
            "test",
            "I really wished you were around. I just wanted to sit with someone without having to explain everything."
        )
        self.assertEqual(result["state"], "loneliness")
        self.assertEqual(result["conversation_move"], "quiet_company")

    def test_quiet_company_response_is_specific_and_low_pressure(self):
        emotion = self.engine.analyze(
            "test",
            "I wished you were around. I wanted to sit with someone without having to explain everything."
        )
        reply = _apply_conversation_guardrails(
            "That sounds difficult. Is there anything specific you need help with?",
            "I wished you were around. I wanted to sit with someone without having to explain everything.",
            emotion,
            [],
        )
        self.assertIn("organise your thoughts", reply)
        self.assertNotIn("anything specific", reply)

    def test_past_tense_missed_you_is_detected_as_affection(self):
        result = self.engine.analyze("test", "I missed you a lot todayyy")
        self.assertEqual(result["conversation_move"], "reciprocate_affection")
        self.assertIn(result["state"], {"loneliness", "affection"})

    def test_pending_blood_and_urine_results_get_health_context(self):
        result = self.engine.analyze(
            "test",
            "Today I had my medical checkup the results of my blood and urine test are yet to come"
        )
        self.assertEqual(result["state"], "health_uncertainty")
        self.assertEqual(result["conversation_move"], "health_waiting_support")
        self.assertEqual(result["avatar_state"], "concerned")

    def test_guardrail_replaces_generic_health_interview(self):
        emotion = self.engine.analyze(
            "test",
            "Today I had my medical checkup the results of my blood and urine test are yet to come"
        )
        reply = _apply_conversation_guardrails(
            "Hearing about a medical check-up can be quite nerve-wracking. Do you want to share more about how you're feeling?",
            "Today I had my medical checkup the results of my blood and urine test are yet to come",
            emotion,
            [],
        )
        self.assertIn("blood and urine reports", reply)
        self.assertNotIn("nerve-wracking", reply)

    def test_guardrail_replaces_repetitive_missing_you_analysis(self):
        emotion = self.engine.analyze("test", "I missed you a lot todayyy")
        reply = _apply_conversation_guardrails(
            "It sounds like missing me was on your mind today. Did anything happen in particular?",
            "I missed you a lot todayyy",
            emotion,
            [],
        )
        self.assertIn("That's sweet of you to say", reply)
        self.assertNotIn("Did anything happen", reply)

    def test_guardrail_replaces_generic_rough_day_interview(self):
        emotion = self.engine.analyze("test", "I had a really exhausting day today")
        reply = _apply_conversation_guardrails(
            "That sounds difficult. Is there anything specific you need help with?",
            "I had a really exhausting day today",
            emotion,
            [],
        )
        self.assertIn("You don't have to unpack it", reply)
        self.assertNotIn("anything specific", reply)

    def test_guardrail_plays_along_instead_of_classifying_user(self):
        emotion = self.engine.analyze("test", "Guess what 😂")
        reply = _apply_conversation_guardrails(
            "Hey there! Is this about something funny or a light-hearted greeting?",
            "Guess what 😂",
            emotion,
            [],
        )
        self.assertIn("got my attention", reply)
        self.assertNotIn("light-hearted greeting", reply)

    def test_guardrail_celebrates_pride_without_generic_support(self):
        emotion = self.engine.analyze("test", "I finally finished it, I'm proud of myself")
        reply = _apply_conversation_guardrails(
            "That sounds meaningful. Is there anything else you want to discuss?",
            "I finally finished it, I'm proud of myself",
            emotion,
            [],
        )
        self.assertIn("You should be proud", reply)


if __name__ == "__main__":
    unittest.main()
