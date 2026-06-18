import unittest
import sys
import os
from dotenv import load_dotenv
load_dotenv()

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

    def test_save_and_load_from_file(self):
        import tempfile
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
        # A non-existent file should not raise an error and should not change history
        self.history.add_user_message("Keep this")
        self.history.load_from_file("some_non_existent_file.json")
        msgs = self.history.get_openai_messages()
        self.assertEqual(len(msgs), 1)
        self.assertEqual(msgs[0]["content"], "Keep this")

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

    def test_send_message_updates_history(self):
        import unittest.mock as mock
        client = GeminiClient(api_key="fake_key", use_local=False)
        
        mock_response = mock.MagicMock()
        mock_response.text = "Hello human, how can I help?"
        client.connector.client = mock.MagicMock()
        client.connector.client.models.generate_content = mock.MagicMock(return_value=mock_response)
        
        history = ChatHistory()
        response = client.send_message("Hi Gemini", history=history)
        
        self.assertEqual(response, "Hello human, how can I help?")
        self.assertEqual(len(history.history), 2)
        self.assertEqual(history.history[0], {"role": "user", "content": "Hi Gemini"})
        self.assertEqual(history.history[1], {"role": "assistant", "content": "Hello human, how can I help?"})
        
        expected_contents = [
            {"role": "user", "parts": ["Hi Gemini"]}
        ]
        client.connector.client.models.generate_content.assert_called_once_with(
            model=client.model,
            contents=expected_contents
        )

    def test_send_message_local_llm_updates_history(self):
        import unittest.mock as mock
        client = GeminiClient(use_local=True)
        
        mock_completion = mock.MagicMock()
        mock_choice = mock.MagicMock()
        mock_choice.message.content = "Hello from Local LLM"
        mock_completion.choices = [mock_choice]
        
        client.connector.local_client = mock.MagicMock()
        client.connector.local_client.chat.completions.create = mock.MagicMock(return_value=mock_completion)
        
        history = ChatHistory()
        response = client.send_message("Hi Local", history=history)
        
        self.assertEqual(response, "Hello from Local LLM")
        self.assertEqual(len(history.history), 2)
        self.assertEqual(history.history[0], {"role": "user", "content": "Hi Local"})
        self.assertEqual(history.history[1], {"role": "assistant", "content": "Hello from Local LLM"})
        
        expected_messages = [
            {"role": "user", "content": "Hi Local"}
        ]
        client.connector.local_client.chat.completions.create.assert_called_once_with(
            model=client.model,
            messages=expected_messages
        )

    def test_send_message_local_llm_fallback_updates_history(self):
        import unittest.mock as mock
        client = GeminiClient(use_local=True)
        client.connector.local_client = None
        
        mock_response = mock.MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "choices": [
                {
                    "message": {
                        "content": "Hello from Local Fallback"
                    }
                }
            ]
        }
        
        history = ChatHistory()
        with mock.patch("requests.post", return_value=mock_response) as mock_post:
            response = client.send_message("Hi Fallback", history=history)
            
            self.assertEqual(response, "Hello from Local Fallback")
            self.assertEqual(len(history.history), 2)
            self.assertEqual(history.history[0], {"role": "user", "content": "Hi Fallback"})
            self.assertEqual(history.history[1], {"role": "assistant", "content": "Hello from Local Fallback"})
            
            mock_post.assert_called_once()
            args, kwargs = mock_post.call_args
            self.assertEqual(kwargs["json"]["messages"], [{"role": "user", "content": "Hi Fallback"}])

if __name__ == '__main__':
    unittest.main()
