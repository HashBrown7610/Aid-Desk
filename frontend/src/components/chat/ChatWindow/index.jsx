import { useEffect, useRef } from 'react';
import { Box, Stack } from '@mui/material';
import MessageBubble, { AssistantShell } from '../MessageBubble';
import TypingIndicator from '../TypingIndicator';
import WelcomePanel from '../WelcomePanel';

const ChatWindow = ({ messages, loading, suggestions, onAsk, onFeedback, disabled }) => {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' });
  }, [messages, loading]);

  if (!messages.length && !loading) {
    return <WelcomePanel suggestions={suggestions} onPick={onAsk} disabled={disabled} />;
  }

  return (
    <Stack spacing={2.5} sx={{ py: 3 }}>
      {messages.map((m) => (
        <MessageBubble key={m.id} message={m} onFeedback={onFeedback} />
      ))}
      {loading && (
        <AssistantShell>
          <TypingIndicator />
        </AssistantShell>
      )}
      <Box ref={endRef} />
    </Stack>
  );
};

export default ChatWindow;
