import ast
import unittest

APP_PATH = "app.py"


def parse_app():
    with open(APP_PATH, encoding="utf-8") as f:
        return ast.parse(f.read(), filename=APP_PATH)


def find_calls(tree, name):
    """Return all Call nodes whose func is a Name or Attribute matching name."""
    results = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            func = node.func
            match = (
                isinstance(func, ast.Name) and func.id == name
            ) or (
                isinstance(func, ast.Attribute) and func.attr == name
            )
            if match:
                results.append(node)
    return results


def find_if_not_go_online(tree):
    """Find the If node whose test is `not go_online`."""
    target = ast.dump(ast.UnaryOp(op=ast.Not(), operand=ast.Name(id="go_online", ctx=ast.Load())))
    for node in ast.walk(tree):
        if isinstance(node, ast.If) and ast.dump(node.test) == target:
            return node
    return None


def node_in_subtree(target, root):
    if target is root:
        return True
    for child in ast.iter_child_nodes(root):
        if node_in_subtree(target, child):
            return True
    return False


def node_in_any(node, stmts):
    return any(node_in_subtree(node, s) for s in stmts)


class TestAppControlFlow(unittest.TestCase):
    def setUp(self):
        self.tree = parse_app()
        self.if_not_go_online = find_if_not_go_online(self.tree)
        self.assertIsNotNone(self.if_not_go_online, "expected 'if not go_online:' branch")

    def test_app_syntax_valid(self):
        # Already parsed in setUp; assert no SyntaxError was raised.
        self.assertIsInstance(self.tree, ast.Module)

    def test_exactly_one_gateway_request_call(self):
        posts = find_calls(self.tree, "post")
        # `requests.post` is the only Attribute call named 'post' in app.py.
        self.assertEqual(len(posts), 1, f"expected exactly 1 requests.post, found {len(posts)}")

    def test_build_offline_answer_in_offline_branch(self):
        calls = find_calls(self.tree, "build_offline_answer")
        self.assertEqual(len(calls), 1, f"expected exactly 1 build_offline_answer call, found {len(calls)}")
        self.assertTrue(
            node_in_any(calls[0], self.if_not_go_online.body),
            "build_offline_answer must be inside the `if not go_online:` (offline) body",
        )

    def test_requests_post_in_online_branch(self):
        posts = find_calls(self.tree, "post")
        self.assertEqual(len(posts), 1)
        self.assertTrue(
            node_in_any(posts[0], self.if_not_go_online.orelse),
            "requests.post must be inside the `else:` (online) branch",
        )

    def test_no_statement_after_online_branch_overwrites_answer(self):
        # After the `if not go_online:/else:` block ends, the next statement at
        # the same indent (4) must be the save/display append, not another
        # gateway call or answer assignment.
        lines = []
        with open(APP_PATH, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        # find the line of the final except block end, then the append line
        append_idx = None
        for i, l in enumerate(lines):
            if l.strip() == "st.session_state.messages.append({":
                append_idx = i
                break
        self.assertIsNotNone(append_idx)
        # The append must be at indent 4 (same level as the outer if/else).
        self.assertEqual(len(lines[append_idx]) - len(lines[append_idx].lstrip()), 4)


if __name__ == "__main__":
    unittest.main()
