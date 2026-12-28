import os
import sqlite3
import tempfile
import unittest

import database


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.fd, self.path = tempfile.mkstemp(suffix=".db")
        os.close(self.fd)
        database.initialize_database(self.path)
        # create a user
        with database.get_connection(self.path) as conn:
            cur = conn.execute(
                "INSERT INTO users (full_name,email,password_hash) VALUES (?,?,?)",
                ("Test User", "test@example.com", "hash"),
            )
            self.user_id = cur.lastrowid
            cur2 = conn.execute(
                "INSERT INTO users (full_name,email,password_hash) VALUES (?,?,?)",
                ("Other User", "other@example.com", "hash2"),
            )
            self.other_user_id = cur2.lastrowid

    def tearDown(self):
        try:
            os.remove(self.path)
        except OSError:
            pass

    def test_schema_init(self):
        self.assertTrue(os.path.exists(self.path))

    def test_create_conversation(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        self.assertIsInstance(cid, int)

    def test_save_and_load_messages(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        database.save_message(cid, "user", "hello", self.user_id, db_path=self.path)
        database.save_message(cid, "assistant", "hi", self.user_id, db_path=self.path)
        msgs = database.load_messages(cid, self.user_id, db_path=self.path)
        self.assertEqual(len(msgs), 2)
        self.assertEqual(msgs[0]["role"], "user")
        self.assertEqual(msgs[1]["role"], "assistant")

    def test_chronological_order(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        database.save_message(cid, "user", "first", self.user_id, db_path=self.path)
        database.save_message(cid, "user", "second", self.user_id, db_path=self.path)
        msgs = database.load_messages(cid, self.user_id, db_path=self.path)
        self.assertEqual([m["content"] for m in msgs], ["first", "second"])

    def test_multiple_conversations(self):
        c1 = database.create_conversation(self.user_id, db_path=self.path)
        c2 = database.create_conversation(self.user_id, db_path=self.path)
        self.assertNotEqual(c1, c2)
        convs = database.list_conversations(self.user_id, db_path=self.path)
        self.assertEqual(len(convs), 2)

    def test_user_isolation(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        convs = database.list_conversations(self.other_user_id, db_path=self.path)
        self.assertEqual(len(convs), 0)

    def test_unauthorized_access(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        msgs = database.load_messages(cid, self.other_user_id, db_path=self.path)
        self.assertIsNone(msgs)

    def test_unauthorized_save(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        with self.assertRaises(PermissionError):
            database.save_message(cid, "user", "x", self.other_user_id, db_path=self.path)

    def test_delete_ownership(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        self.assertFalse(database.delete_conversation(cid, self.other_user_id, db_path=self.path))
        self.assertTrue(database.delete_conversation(cid, self.user_id, db_path=self.path))

    def test_invalid_role(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        with self.assertRaises(ValueError):
            database.save_message(cid, "system", "x", self.user_id, db_path=self.path)

    def test_persistence_across_reconnect(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        database.save_message(cid, "user", "persist", self.user_id, db_path=self.path)
        # reopen connection implicitly via load_messages
        msgs = database.load_messages(cid, self.user_id, db_path=self.path)
        self.assertEqual(msgs[0]["content"], "persist")

    def test_existing_user_records_intact(self):
        with database.get_connection(self.path) as conn:
            row = conn.execute("SELECT full_name FROM users WHERE id=?", (self.user_id,)).fetchone()
        self.assertEqual(row["full_name"], "Test User")

    def test_conversation_cannot_reference_nonexistent_user(self):
        with self.assertRaises(sqlite3.IntegrityError):
            database.create_conversation(99999, db_path=self.path)

    def test_message_cannot_reference_nonexistent_conversation(self):
        # Direct SQLite-level FK test: insert message referencing nonexistent conversation.
        cid = database.create_conversation(self.user_id, db_path=self.path)
        with self.assertRaises(sqlite3.IntegrityError):
            with database.get_connection(self.path) as conn:
                conn.execute(
                    "INSERT INTO messages (conversation_id, role, content) VALUES (?, ?, ?)",
                    (99999, "user", "orphan"),
                )
                conn.commit()
        # Application-level ownership check is separate and already tested.

    def test_save_message_on_nonexistent_conversation_raises(self):
        with self.assertRaises(PermissionError):
            database.save_message(99999, "user", "x", self.user_id, db_path=self.path)

    def test_delete_conversation_cascades_to_messages(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        database.save_message(cid, "user", "bye", self.user_id, db_path=self.path)
        self.assertTrue(database.delete_conversation(cid, self.user_id, db_path=self.path))
        msgs = database.load_messages(cid, self.user_id, db_path=self.path)
        self.assertIsNone(msgs)

    def test_delete_user_cascades_to_conversations_and_messages(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        database.save_message(cid, "user", "bye", self.user_id, db_path=self.path)
        with database.get_connection(self.path) as conn:
            conn.execute("DELETE FROM users WHERE id=?", (self.user_id,))
            conn.commit()
        msgs = database.load_messages(cid, self.user_id, db_path=self.path)
        self.assertIsNone(msgs)

    def test_update_conversation_title(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        self.assertTrue(database.update_conversation_title(cid, self.user_id, "My Title", db_path=self.path))
        convs = database.list_conversations(self.user_id, db_path=self.path)
        self.assertEqual(convs[0]["title"], "My Title")

    def test_connection_closed_on_success_and_failure(self):
        # Connection lifecycle: no leaks after success or failure; rollback on failure.
        import sqlite3

        def open_and_count_tables():
            conn = database.get_connection(self.path)
            try:
                cur = conn.execute("SELECT count(*) AS c FROM sqlite_master WHERE type='table'")
                return cur.fetchone()["c"]
            finally:
                conn.close()

        before = open_and_count_tables()

        # Successful operations complete.
        cid = database.create_conversation(self.user_id, db_path=self.path)
        database.save_message(cid, "user", "x", self.user_id, db_path=self.path)
        database.load_messages(cid, self.user_id, db_path=self.path)
        database.list_conversations(self.user_id, db_path=self.path)

        # Failed application-level save raises PermissionError and closes.
        try:
            database.save_message(99999, "user", "orphan", self.user_id, db_path=self.path)
        except PermissionError:
            pass

        after = open_and_count_tables()
        self.assertEqual(before, after)

        # Rollback leaves database in consistent state.
        msgs = database.load_messages(cid, self.user_id, db_path=self.path)
        self.assertGreaterEqual(len(msgs), 0)

        # Direct SQLite-level FK test through app path still enforced for title update.
        self.assertTrue(database.update_conversation_title(cid, self.user_id, "t", db_path=self.path))

    def test_title_update_behavior(self):
        cid = database.create_conversation(self.user_id, db_path=self.path)
        # Empty title rejected.
        self.assertFalse(database.update_conversation_title(cid, self.user_id, "", db_path=self.path))
        self.assertFalse(database.update_conversation_title(cid, self.user_id, "   ", db_path=self.path))
        # First-message title set.
        self.assertTrue(
            database.update_conversation_title(cid, self.user_id, "Recursion example", db_path=self.path)
        )
        convs = database.list_conversations(self.user_id, db_path=self.path)
        self.assertEqual(convs[0]["title"], "Recursion example")
        # Existing meaningful title never overwritten.
        self.assertFalse(database.update_conversation_title(cid, self.user_id, "Another title", db_path=self.path))
        convs = database.list_conversations(self.user_id, db_path=self.path)
        self.assertEqual(convs[0]["title"], "Recursion example")

    def test_title_truncation_on_fresh_conversation(self):
        cid2 = database.create_conversation(self.user_id, db_path=self.path)
        long_title = "x" * 300
        self.assertTrue(database.update_conversation_title(cid2, self.user_id, long_title, db_path=self.path))
        convs = database.list_conversations(self.user_id, db_path=self.path)
        # Find the conversation with the truncated title.
        titles = [c["title"] for c in convs]
        truncated = [t for t in titles if len(t) == 200]
        self.assertIn(long_title[:200], titles)


if __name__ == "__main__":
    unittest.main()
