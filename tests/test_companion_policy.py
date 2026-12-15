import unittest

from app.companion import needs_memory_recall, response_token_budget, should_learn


class NanduConversationPolicyTests(unittest.TestCase):
    def test_memory_recall_is_detected_for_relationship_history(self):
        self.assertTrue(needs_memory_recall("Do you remember the promise I made to Priyanka?"))

    def test_ordinary_banter_does_not_trigger_expensive_recall(self):
        self.assertFalse(needs_memory_recall("Tell me something funny 😂"))

    def test_durable_preferences_trigger_learning(self):
        self.assertTrue(should_learn("From now on, I prefer shorter replies for simple chats."))

    def test_temporary_mood_is_not_saved_as_a_durable_fact(self):
        self.assertFalse(should_learn("I feel a little lonely tonight."))

    def test_response_budget_adapts_to_short_and_deep_requests(self):
        self.assertLess(response_token_budget("Goodnight, baby ❤️"), response_token_budget("Please explain in detail what you think."))

    def test_emotional_disclosure_gets_more_room_than_small_talk(self):
        self.assertGreater(response_token_budget("I feel empty and I don't know what to do."), response_token_budget("Hey, what's up?"))


if __name__ == "__main__":
    unittest.main()
