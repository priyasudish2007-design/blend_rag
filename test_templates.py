import unittest
from templates import build_offline_answer


class TestTemplates(unittest.TestCase):

    def test_empty_returns_fallback(self):
        ans = build_offline_answer("recursion", [])
        self.assertIn("couldn't find reliable information", ans)

    def test_code_indentation_preserved(self):
        docs = [{"source": "a.html", "text": "[CODE EXAMPLE]\ndef f():\n    return 1\n[END CODE EXAMPLE]"}]
        ans = build_offline_answer("f", docs)
        self.assertIn("    return 1", ans)

    def test_source_preserved(self):
        docs = [{"source": "python_recursion.html", "text": "Recursion is self-call."}]
        ans = build_offline_answer("recursion", docs)
        self.assertIn("python_recursion.html", ans)

    def test_no_fabricated_output(self):
        docs = [{"source": "a.html", "text": "[CODE EXAMPLE]\nx=1\n[END CODE EXAMPLE]"}]
        ans = build_offline_answer("x", docs)
        self.assertNotIn("Expected output", ans)

    def test_output_shown_when_present(self):
        docs = [{"source": "a.html", "text": "[CODE EXAMPLE]\nprint(1)\n[END CODE EXAMPLE]\nOutput: 1"}]
        ans = build_offline_answer("x", docs)
        self.assertIn("Expected output", ans)
        self.assertIn("1", ans)

    def test_multiple_blocks_not_combined(self):
        docs = [{"source": "a.html", "text": "[CODE EXAMPLE]\na=1\n[END CODE EXAMPLE]\n\n[CODE EXAMPLE]\nb=2\n[END CODE EXAMPLE]"}]
        ans = build_offline_answer("x", docs)
        self.assertIn("a=1", ans)
        self.assertIn("b=2", ans)

    def test_no_code_message(self):
        docs = [{"source": "a.html", "text": "Just text, no code."}]
        ans = build_offline_answer("x", docs)
        self.assertIn("No code example is available", ans)


if __name__ == "__main__":
    unittest.main()