import { useCallback, useState } from 'react';
import { chatService, getErrorMessage } from '../services';
import { STRINGS } from '../constants';

let nextId = 1;

// 429 = per-visitor rate limit: show our own friendly line instead of "server not reachable"
const errorMessage = (error) =>
  error?.response?.status === 429
    ? { title: STRINGS.rateLimited, text: '' }
    : { text: getErrorMessage(error) };

// Holds the conversation and talks to the API. Screens just call ask() and render messages.
const useChat = () => {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);

  const ask = useCallback(async (question) => {
    const text = question.trim();
    if (!text || loading) return;
    const pendingId = nextId++;
    setMessages((m) => [...m, { id: pendingId, role: 'user', text }]);
    setLoading(true);
    try {
      const result = await chatService.ask(text);
      setMessages((m) => [
        // replace the raw question with the redacted one the server actually processed
        ...m.map((msg) => (msg.id === pendingId ? { ...msg, text: result.question } : msg)),
        { id: nextId++, role: 'assistant', result },
      ]);
    } catch (error) {
      setMessages((m) => [...m, { id: nextId++, role: 'error', ...errorMessage(error) }]);
    } finally {
      setLoading(false);
    }
  }, [loading]);

  const sendFeedback = useCallback(async (messageId, logId, helpful) => {
    setMessages((m) => m.map((msg) => (msg.id === messageId ? { ...msg, feedback: helpful } : msg)));
    try {
      await chatService.sendFeedback(logId, helpful);
    } catch {
      /* feedback is best-effort */
    }
  }, []);

  const clear = useCallback(() => setMessages([]), []);

  return { messages, loading, ask, sendFeedback, clear };
};

export default useChat;
