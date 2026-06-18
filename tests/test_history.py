import unittest
import os
import tempfile
import sys

# Thêm thư mục gốc vào path để import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.memory import ChatHistory

class TestChatHistory(unittest.TestCase):
    def setUp(self):
        self.history = ChatHistory()

    def test_add_user_message(self):
        self.history.add_user_message("Hello")
        msgs = self.history.get_openai_messages()
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["role"], "user")
        self.assertEqual(msgs[0]["content"], "Hello")

    def test_add_model_message(self):
        self.history.add_model_message("Hi there")
        msgs = self.history.get_openai_messages()
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["role"], "assistant")
        self.assertEqual(msgs[0]["content"], "Hi there")

    def test_get_gemini_messages(self):
        self.history.add_user_message("Hello")
        self.history.add_model_message("Hi")
        gemini_msgs = self.history.get_gemini_messages()
        self.assertEqual(len(gemini_msgs), 2)
        self.assertEqual(gemini_msgs[0]["role"], "user")
        self.assertEqual(gemini_msgs[0]["parts"][0]["text"], "Hello")
        self.assertEqual(gemini_msgs[1]["role"], "model")
        self.assertEqual(gemini_msgs[1]["parts"][0]["text"], "Hi")

    def test_clear_history(self):
        self.history.add_user_message("Hello")
        self.history.clear()
        self.assertEqual(len(self.history.get_openai_messages()), 0)
        self.assertIsNone(self.history.last_usage_metadata)

    def test_save_and_load_from_file(self):
        self.history.add_user_message("Hello")
        self.history.add_model_message("Hi there")
        
        with tempfile.TemporaryDirectory() as tmpdir:
            file_path = os.path.join(tmpdir, "chat_history.json")
            self.history.save_to_file(file_path)
            
            # Check file exists
            self.assertTrue(os.path.exists(file_path))
            
            # Load into a new history object
            new_history = ChatHistory()
            new_history.load_from_file(file_path)
            
            msgs = new_history.get_openai_messages()
            self.assertEqual(len(msgs), 2)
            self.assertEqual(msgs[0]["role"], "user")
            self.assertEqual(msgs[0]["content"], "Hello")
            self.assertEqual(msgs[1]["role"], "assistant")
            self.assertEqual(msgs[1]["content"], "Hi there")

    def test_load_from_non_existent_file(self):
        self.history.add_user_message("Keep this")
        self.history.load_from_file("some_non_existent_file.json")
        msgs = self.history.get_openai_messages()
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["content"], "Keep this")

if __name__ == '__main__':
    unittest.main()
