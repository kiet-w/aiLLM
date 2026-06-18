import unittest
import os
import sys
import unittest.mock as mock

# Thêm thư mục gốc vào path để import
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from src.core.memory import ChatHistory
from src.llm import GeminiClient, stream_chat

class TestGeminiClientMock(unittest.IsolatedAsyncioTestCase):
    def test_client_initialization_no_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            client = GeminiClient(api_key=None, use_local=False)
            self.assertIsNone(client.client)

    def test_client_send_message_no_key_error(self):
        client = GeminiClient(api_key=None, use_local=False)
        response = client.send_message("Hello")
        self.assertTrue("Lỗi" in response or "Gemini Cloud Client chưa được khởi tạo" in response)

    def test_send_message_updates_history(self):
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
            {"role": "user", "parts": [{"text": "Hi Gemini"}]}
        ]
        client.connector.client.models.generate_content.assert_called_once_with(
            model=client.model,
            contents=expected_contents
        )

    def test_send_message_local_llm_updates_history(self):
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

    async def test_async_stream_chat_mock_mode(self):
        # Test mock mode streaming directly using async stream_chat
        client = GeminiClient(api_key="your_api_key_here", use_local=False)
        history = ChatHistory()
        chunks = []
        async for chunk in stream_chat("Test Mock", history, client):
            chunks.append(chunk)
            
        full_text = "".join(chunks)
        self.assertTrue("[MOCK]" in full_text)
        self.assertEqual(len(history.history), 2)

if __name__ == '__main__':
    unittest.main()
