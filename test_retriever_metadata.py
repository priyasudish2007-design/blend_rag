import json
import os
import unittest

import retriever


class TestRetrieverMetadata(unittest.TestCase):
    def setUp(self):
        self.docs = retriever.load_html_documents("knowledge_base")
        self.assertEqual(len(self.docs), 17)

    def test_all_chunks_have_source_and_text(self):
        for d in self.docs:
            self.assertIn("source", d)
            self.assertIn("text", d)
            self.assertTrue(d["source"])
            self.assertTrue(d["text"].strip())

    def test_metadata_fields_exist(self):
        for d in self.docs:
            for field in ("document_title", "section_heading", "topic_tags", "content_type"):
                self.assertIn(field, d)

    def test_document_titles_extracted(self):
        titles = {d["source"]: d["document_title"] for d in self.docs}
        self.assertEqual(titles["python_recursion.html"], "Python Recursion")
        self.assertEqual(titles["python_functions.html"], "Python Functions")
        self.assertEqual(titles["python_lists_dictionaries.html"], "Python Lists and Dictionaries")

    def test_topic_tags_sensible(self):
        tags = set()
        for d in self.docs:
            tags.update(d["topic_tags"])
        self.assertIn("recursion", tags)
        self.assertIn("lists", tags)
        self.assertIn("dictionaries", tags)
        self.assertIn("file-handling", tags)
        self.assertIn("exceptions", tags)

    def test_content_type_values_valid(self):
        valid = {"explanation", "code", "example", "output", "mixed", "unknown"}
        for d in self.docs:
            self.assertIn(d["content_type"], valid)

    def test_section_heading_correctness_and_no_key_terminology_regression(self):
        # Classes chunk that previously regressed to 'Key Terminology' must now be 'Basic Inheritance'.
        classes_sections = [d["section_heading"] for d in self.docs if d["source"] == "python_classes_objects.html"]
        self.assertIn("Basic Inheritance", classes_sections)
        self.assertNotIn("Key Terminology", classes_sections)

        # Recursion sections must include correct preceding headings.
        recursion_sections = [d["section_heading"] for d in self.docs if d["source"] == "python_recursion.html"]
        self.assertIn("Recursive Sum of Numbers", recursion_sections)
        self.assertIn("Exercise 2: Sum of a list", recursion_sections)

    def test_chunk_count_and_text_unchanged(self):
        self.assertEqual(len(self.docs), 17)
        # If baseline snapshot exists, compare text and source in order.
        if os.path.exists("/tmp/blend_baseline_chunks.json"):
            baseline = json.load(open("/tmp/blend_baseline_chunks.json"))
            self.assertEqual(len(self.docs), len(baseline))
            for i, (curr, base) in enumerate(zip(self.docs, baseline)):
                self.assertEqual(curr["source"], base["source"], f"Source mismatch at {i}")
                self.assertEqual(curr["text"], base["text"], f"Text mismatch at {i}")

    def test_retrieve_scoring_unchanged(self):
        # Scores for fixed query set against current docs match expected baseline scores.
        queries = [
            ("what is recursion", 17, "python_recursion.html"),
            ("factorial recursive function", 27, "python_recursion.html"),
            ("while loop example", 38, "python_loops.html"),
            ("FileNotFoundError handling", 13, "python_file_handling.html"),
        ]
        for q, expected_score, expected_src in queries:
            res = retriever.retrieve(q, self.docs, top_k=3)
            self.assertTrue(res)
            self.assertEqual(res[0]["score"], expected_score)
            self.assertEqual(res[0]["source"], expected_src)

    def test_empty_or_malformed_metadata_does_not_crash(self):
        malformed = [{"source": "x.html", "text": "recursion fibonacci base case"}]
        res = retriever.retrieve("recursion", malformed, top_k=3)
        self.assertTrue(res)

    def test_unknown_content_type_handled(self):
        chunk = {"source": "x.html", "text": "12345"}
        self.assertIn(retriever._classify_content_type(chunk["text"]),
                      {"unknown", "explanation"})


if __name__ == "__main__":
    unittest.main()
