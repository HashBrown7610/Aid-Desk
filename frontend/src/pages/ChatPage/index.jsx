import { useState } from 'react';
import { Alert, Box, Button, Container, Drawer } from '@mui/material';
import QuestionAnswerOutlinedIcon from '@mui/icons-material/QuestionAnswerOutlined';
import { ChatInput, ChatWindow, Disclaimer, Sidebar } from '../../components';
import { useApi, useChat, useServerWake } from '../../hooks';
import { chatService } from '../../services';
import { STRINGS } from '../../constants';
import { colors } from '../../theme';

const SIDEBAR_WIDTH = 320;

const ChatPage = () => {
  const { messages, loading, ask, sendFeedback, clear } = useChat();
  const { data: questions } = useApi(chatService.getCommonQuestions);
  // wakes the sleeping free-tier backend on page load; sending waits until it answers
  const { health, error: healthError, ready, waking } = useServerWake();
  const [drawerOpen, setDrawerOpen] = useState(false);

  const askFromSidebar = (q) => {
    setDrawerOpen(false);
    ask(q);
  };

  const sidebar = (
    <Sidebar questions={questions || []} health={health} onAsk={askFromSidebar}
      onClear={clear} disabled={loading || !ready} canClear={messages.length > 0} />
  );

  return (
    <Box sx={{ display: 'flex', height: '100%' }}>
      {/* desktop sidebar */}
      <Box component="aside" sx={{ display: { xs: 'none', md: 'block' }, width: SIDEBAR_WIDTH, flexShrink: 0,
        borderRight: `1px solid ${colors.border}`, bgcolor: colors.surface }}>
        {sidebar}
      </Box>
      {/* mobile drawer */}
      <Drawer open={drawerOpen} onClose={() => setDrawerOpen(false)} sx={{ display: { md: 'none' } }}
        slotProps={{ paper: { sx: { width: SIDEBAR_WIDTH } } }}>
        {sidebar}
      </Drawer>

      <Box sx={{ flex: 1, minWidth: 0, display: 'flex', flexDirection: 'column' }}>
        <Box sx={{ flex: 1, overflowY: 'auto' }}>
          <Container maxWidth="md" sx={{ pt: 2 }}>
            <Button sx={{ display: { md: 'none' }, mb: 1 }} startIcon={<QuestionAnswerOutlinedIcon />}
              onClick={() => setDrawerOpen(true)}>
              Common questions
            </Button>
            {!messages.length && <Disclaimer />}
            {waking && (
              <Alert severity="info" sx={{ mt: 2 }}>{STRINGS.wakingServer}</Alert>
            )}
            {(healthError || (health && !health.ok)) && (
              <Alert severity="warning" sx={{ mt: 2 }}>
                {healthError ? "Can't reach the AidDesk server." : health.error}
              </Alert>
            )}
            <ChatWindow messages={messages} loading={loading} suggestions={(questions || []).slice(0, 4)}
              onAsk={ask} onFeedback={sendFeedback} disabled={!ready} />
          </Container>
        </Box>
        <Box sx={{ borderTop: `1px solid ${colors.border}`, bgcolor: colors.background, py: 1.5 }}>
          <Container maxWidth="md">
            <ChatInput onSend={ask} disabled={loading} sendDisabled={!ready} />
          </Container>
        </Box>
      </Box>
    </Box>
  );
};

export default ChatPage;
