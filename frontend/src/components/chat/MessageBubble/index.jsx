import { Avatar, Box, Paper, Typography } from '@mui/material';
import ErrorOutlineIcon from "@mui/icons-material/ErrorOutlined";
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';
import logo from '../../../assets/images/logo.svg';
import AnswerContent from '../AnswerContent';
import SourceList from '../SourceList';
import FeedbackBar from '../FeedbackBar';
import HandoffCard from '../../cards/HandoffCard';
import ReferralCard from '../../cards/ReferralCard';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

const UserBubble = ({ text }) => (
  <Box sx={{ display: 'flex', justifyContent: 'flex-end' }}>
    <Paper elevation={0} sx={{ px: 2, py: 1.25, maxWidth: '80%', borderRadius: '16px 16px 4px 16px',
      bgcolor: colors.primary, color: '#fff' }}>
      <Typography variant="body1">{text}</Typography>
    </Paper>
  </Box>
);

const AssistantShell = ({ children }) => (
  <Box sx={{ display: 'flex', gap: 1.5, alignItems: 'flex-start' }}>
    <Avatar src={logo} alt="AidDesk" sx={{ width: 32, height: 32, mt: 0.5 }} />
    <Paper variant="outlined" sx={{ px: 2, py: 1.5, flex: 1, minWidth: 0, borderRadius: '4px 16px 16px 16px' }}>
      {children}
    </Paper>
  </Box>
);

const AssistantBubble = ({ message, onFeedback }) => {
  const r = message.result;
  return (
    <AssistantShell>
      <AnswerContent text={r.text} citations={r.citations} />
      <SourceList citations={r.citations} />
      {r.referrals.map((o, i) => (
        <ReferralCard key={o.key} office={o} primary={r.status === 'referred' && i === 0} />
      ))}
      {r.handoff && <HandoffCard office={r.handoff} />}
      {r.pii_redacted && (
        <Typography variant="caption" color="text.secondary" sx={{ display: 'flex', gap: 0.5, mt: 1.25 }}>
          <LockOutlinedIcon sx={{ fontSize: 14, mt: '2px' }} /> {STRINGS.piiRedacted}
        </Typography>
      )}
      {r.status === 'answered' && (
        <FeedbackBar value={message.feedback} onRate={(helpful) => onFeedback(message.id, r.id, helpful)} />
      )}
    </AssistantShell>
  );
};

// title defaults to "server not reachable"; a rate-limit error brings its own title and no detail
const ErrorBubble = ({ title, text }) => (
  <AssistantShell>
    <Typography color="error" sx={{ display: 'flex', gap: 1, alignItems: 'center' }}>
      <ErrorOutlineIcon fontSize="small" /> {title || STRINGS.apiDown}
    </Typography>
    {text && <Typography variant="caption" color="text.secondary">{text}</Typography>}
  </AssistantShell>
);

const MessageBubble = ({ message, onFeedback }) => {
  if (message.role === 'user') return <UserBubble text={message.text} />;
  if (message.role === 'error') return <ErrorBubble title={message.title} text={message.text} />;
  return <AssistantBubble message={message} onFeedback={onFeedback} />;
};

export { AssistantShell };
export default MessageBubble;
