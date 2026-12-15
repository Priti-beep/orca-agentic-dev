import os
import tempfile
import unittest
from pathlib import Path

from app import memory, postgres_memory


class MemoryStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.previous = os.environ.get("ORCA_DATA_DIR")
        os.environ["ORCA_DATA_DIR"] = self.temp_dir.name
        memory.initialize()

    def tearDown(self):
        if self.previous is None:
            os.environ.pop("ORCA_DATA_DIR", None)
        else:
            os.environ["ORCA_DATA_DIR"] = self.previous
        self.temp_dir.cleanup()

    def test_messages_persist_in_order(self):
        memory.save_message("chat-1", "user", "Hello Nandu")
        memory.save_message("chat-1", "assistant", "Hey, I'm here.")
        self.assertEqual(
            memory.recent_messages("chat-1"),
            [
                {"role": "user", "content": "Hello Nandu"},
                {"role": "assistant", "content": "Hey, I'm here."},
            ],
        )

    def test_conversations_are_isolated(self):
        memory.save_message("chat-a", "user", "First chat")
        memory.save_message("chat-b", "user", "Second chat")
        self.assertEqual(memory.recent_messages("chat-a")[0]["content"], "First chat")
        self.assertEqual(memory.recent_messages("chat-b")[0]["content"], "Second chat")

    def test_memories_are_deduplicated_and_searchable(self):
        self.assertTrue(memory.save_memory("User prefers text-only conversations"))
        self.assertFalse(memory.save_memory("User prefers text-only conversations"))
        self.assertEqual(
            memory.search_memories("text-only conversations"),
            ["User prefers text-only conversations"],
        )

    def test_transcript_search_extracts_real_words_and_promise_variants(self):
        terms = postgres_memory.extract_search_terms(
            "Do you remember the promise I made to Priyanka and why letting her go hurt?"
        )
        self.assertIn("priyanka", terms)
        self.assertIn("promise", terms)
        self.assertIn("promised", terms)
        self.assertNotIn("you", terms)
        self.assertNotIn("the", terms)

    def test_learning_cursor_advances(self):
        memory.save_message("chat-1", "user", "I prefer concise replies.")
        rows = memory.messages_after(memory.get_learning_cursor())
        self.assertEqual(len(rows), 1)
        memory.set_learning_cursor(rows[-1]["id"])
        self.assertEqual(memory.messages_after(memory.get_learning_cursor()), [])


if __name__ == "__main__":
    unittest.main()
