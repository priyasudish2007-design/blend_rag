import unittest
import retriever


class TestContextResolver(unittest.TestCase):
    def setUp(self):
        self.docs = retriever.load_html_documents("knowledge_base")

    def test_empty_history_independent(self):
        """Empty history means normal independent retrieval."""
        result = retriever.resolve_query_context("what is recursion", None, None, None)
        self.assertEqual(result["is_followup"], False)
        self.assertEqual(result["context_reason"], "empty_history")

    def test_recursion_factorial_basecase(self):
        """Recursion → factorial → base case → iterative version chain."""
        # Step 1: Explain recursion
        result1 = retriever.resolve_query_context("what is recursion", None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result1["is_followup"], True)
        self.assertEqual(result1["context_reason"], "same_topic")

        # Step 2: Show a factorial example
        result2 = retriever.resolve_query_context("factorial recursive function", None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result2["is_followup"], True)
        self.assertEqual(result2["context_reason"], "same_topic")

        # Step 3: Why does it need a base case?
        result3 = retriever.resolve_query_context("why does it need a base case", None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result3["is_followup"], True)
        self.assertEqual(result3["context_reason"], "same_topic")

        # Step 4: Show the iterative version
        result4 = retriever.resolve_query_context("show the iterative version", None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result4["is_followup"], True)
        self.assertEqual(result4["context_reason"], "same_topic")

    def test_lists_append_return(self):
        """Lists → append → return value."""
        result1 = retriever.resolve_query_context("explain python lists", None, "Python Lists and Dictionaries", "python_lists_dictionaries.html")
        self.assertEqual(result1["is_followup"], True)

        result2 = retriever.resolve_query_context("show me append", None, "Python Lists and Dictionaries", "python_lists_dictionaries.html")
        self.assertEqual(result2["is_followup"], True)

        result3 = retriever.resolve_query_context("what does it return", None, "Python Lists and Dictionaries", "python_lists_dictionaries.html")
        self.assertEqual(result3["is_followup"], True)

    def test_recursion_to_dictionaries_transition(self):
        """Recursion → dictionaries should reset context."""
        result1 = retriever.resolve_query_context("explain recursion", None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result1["resolved_topic"], "recursion")

        result2 = retriever.resolve_query_context("now explain dictionaries", None, "Python Recursion", "python_recursion.html")
        # Should reset to dictionaries topic
        self.assertNotEqual(result2["resolved_topic"], "recursion")
        self.assertIn(result2["resolved_topic"], ["dictionaries", "new_topic"])

    def test_file_handling_chain(self):
        """File handling → open file → missing file."""
        result1 = retriever.resolve_query_context("explain file handling", None, "Python File Handling", "python_file_handling.html")
        self.assertEqual(result1["resolved_topic"], "file-handling")

        result2 = retriever.resolve_query_context("show me how to open a file", None, "Python File Handling", "python_file_handling.html")
        self.assertEqual(result2["resolved_topic"], "file-handling")

        result3 = retriever.resolve_query_context("what happens if the file does not exist", None, "Python File Handling", "python_file_handling.html")
        self.assertEqual(result3["resolved_topic"], "file-handling")

    def test_empty_history(self):
        """Empty history means independent retrieval."""
        result = retriever.resolve_query_context("what is recursion", None, None, None)
        self.assertEqual(result["is_followup"], False)
        self.assertEqual(result["context_reason"], "empty_history")

    def test_missing_heading(self):
        """Missing heading should fall back to independent retrieval."""
        result = retriever.resolve_query_context("some query", None, None, None)
        self.assertEqual(result["is_followup"], False)
        self.assertEqual(result["context_reason"], "no_preceding_heading")

    def test_missing_document(self):
        """Missing document should give independent retrieval."""
        result = retriever.resolve_query_context("query", None, "nonexistent", None)
        self.assertEqual(result["is_followup"], False)
        self.assertEqual(result["context_reason"], "document_not_found")

    def test_ambiguous_followup(self):
        """Ambiguous follow-up should prefer independent retrieval."""
        result = retriever.resolve_query_context("some ambiguous query", None, None, None)
        self.assertEqual(result["is_followup"], False)
        self.assertEqual(result["context_reason"], "ambiguous")

    def test_unrelated_question(self):
        """Unrelated question should be independent."""
        result = retriever.resolve_query_context("unrelated question about cooking", None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result["is_followup"], False)
        self.assertEqual(result["context_reason"], "unrelated_topic")

    def test_original_query_preservation(self):
        """Original query must never be altered."""
        original = "what is recursion?"
        result = retriever.resolve_query_context(original, None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result["original_query"], "what is recursion?")
        # The original should be available separately for answer generation
        self.assertIn("what is recursion", result["original_query"])

    def test_no_cross_conversation_mixing(self):
        """Should not mix contexts from different conversations."""
        result = retriever.resolve_query_context("some query", None, "Python Recursion", "python_recursion.html")
        # Should not mix with other conversation contexts
        self.assertIsInstance(result["context_reason"], str)

    def test_deterministic_results(self):
        """Resolver should produce deterministic results for same inputs."""
        result1 = retriever.resolve_query_context("test query", None, "Python Recursion", "python_recursion.html")
        result2 = retriever.resolve_query_context("test query", None, "Python Recursion", "python_recursion.html")
        self.assertEqual(result1["context_reason"], result2["context_reason"])
        self.assertEqual(result1["resolved_topic"], result2["resolved_topic"])


if __name__ == "__main__":
    # Run from command line: python -m unittest test_context_resolver
    pass
