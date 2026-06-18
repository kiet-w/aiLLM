import unittest
import sys
import os

# Thêm thư mục gốc vào path để có thể import các module
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.agent.memory import ChatHistory
from src.models.llm_client import GeminiClient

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
        self.assertEqual(gemini_msgs[0]["parts"][0], "Hello")
        self.assertEqual(gemini_msgs[1]["role"], "model")
        self.assertEqual(gemini_msgs[1]["parts"][0], "Hi")

    def test_clear_history(self):
        self.history.add_user_message("Hello")
        self.history.clear()
        self.assertEqual(len(self.history.get_openai_messages()), 0)

class TestGeminiClientMock(unittest.TestCase):
    def test_client_initialization_no_key(self):
        # Khóa môi trường để tránh bị ảnh hưởng bởi biến môi trường có sẵn
        import unittest.mock as mock
        with mock.patch.dict(os.environ, {}, clear=True):
            client = GeminiClient(api_key=None, use_local=False)
            self.assertIsNone(client.client)

    def test_client_send_message_no_key_error(self):
        client = GeminiClient(api_key=None, use_local=False)
        response = client.send_message("Hello")
        self.assertTrue("Error" in response or "Gemini Client chưa được cấu hình" in response)

if __name__ == '__main__':
    unittest.main()
