import os
import tempfile
import unittest

from app import memory


class KnowledgeBaseTests(unittest.TestCase):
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

    def test_knowledge_upsert_and_search(self):
        self.assertTrue(memory.upsert_knowledge(
            "ORCA is the user's personal AI companion",
            category="project", subject="ORCA", evidence="I am building ORCA",
        ))
        self.assertFalse(memory.upsert_knowledge(
            "ORCA is the user's personal AI companion",
            category="project", subject="ORCA",
        ))
        results = memory.search_knowledge("personal AI companion")
        self.assertTrue(any("ORCA" in item["content"] for item in results))

    def test_legacy_memory_is_available_in_knowledge_search(self):
        memory.save_memory("User prefers concise technical explanations")
        self.assertIn(
            "User prefers concise technical explanations",
            memory.search_memories("concise technical"),
        )

    def test_summary_persists_per_conversation(self):
        memory.save_summary("chat-a", "Working on ORCA memory upgrades.", 42)
        self.assertEqual(memory.get_summaries("chat-a"), ["Working on ORCA memory upgrades."])
        self.assertEqual(memory.get_summaries("chat-b"), [])

    def test_deactivate_removes_knowledge_from_search(self):
        memory.upsert_knowledge("Temporary test knowledge", category="general")
        item = memory.search_knowledge("temporary test")
        self.assertTrue(item)
        self.assertTrue(memory.deactivate_knowledge(item[0]["id"]))
        self.assertEqual(memory.search_knowledge("temporary test"), [])


    def test_explicit_relations_are_retrievable(self):
        memory.upsert_knowledge("ORCA is the personal companion project", category="project")
        memory.upsert_knowledge("ORCA uses a SQLite knowledge base", category="project")
        self.assertTrue(memory.add_knowledge_relation(
            "ORCA is the personal companion project",
            "uses",
            "ORCA uses a SQLite knowledge base",
        ))
        first = memory.get_knowledge_by_content("ORCA is the personal companion project")
        edges = memory.get_related_knowledge([first["id"]])
        self.assertEqual(len(edges), 1)
        self.assertEqual(edges[0]["relation"], "uses")

    def test_explicit_correction_supersedes_old_fact(self):
        memory.upsert_knowledge("ORCA uses hosted inference", category="project")
        memory.upsert_knowledge("ORCA uses local Ollama inference", category="project")
        self.assertTrue(memory.supersede_knowledge(
            "ORCA uses hosted inference", "ORCA uses local Ollama inference"
        ))
        self.assertIsNone(memory.get_knowledge_by_content(
            "ORCA uses hosted inference", active_only=True
        ))
        self.assertIsNotNone(memory.get_knowledge_by_content(
            "ORCA uses local Ollama inference", active_only=True
        ))
        self.assertEqual(memory.search_knowledge("hosted inference"), [])


if __name__ == "__main__":
    unittest.main()
