import { Box, Button, Divider, Stack, Typography } from '@mui/material';
import RestartAltIcon from '@mui/icons-material/RestartAlt';
import QuestionButton from '../../buttons/QuestionButton';
import Disclaimer from '../../common/Disclaimer';
import { STRINGS } from '../../../constants';
import { formatDate } from '../../../utils';

const groupByTopic = (questions = []) =>
  questions.reduce((acc, q) => ({ ...acc, [q.topic]: [...(acc[q.topic] || []), q.q] }), {});

const Sidebar = ({ questions, health, onAsk, onClear, disabled, canClear }) => {
  const groups = groupByTopic(questions);
  return (
    <Box sx={{ p: 2.5, display: 'flex', flexDirection: 'column', gap: 2, height: '100%', overflowY: 'auto' }}>
      <Typography variant="subtitle2" sx={{ fontWeight: 800 }}>{STRINGS.commonQuestions}</Typography>
      {Object.entries(groups).map(([topic, qs]) => (
        <Box key={topic}>
          <Typography variant="overline" color="text.secondary" sx={{ lineHeight: 2 }}>{topic}</Typography>
          <Stack spacing={1}>
            {qs.map((q) => <QuestionButton key={q} question={q} onClick={onAsk} disabled={disabled} />)}
          </Stack>
        </Box>
      ))}

      <Button startIcon={<RestartAltIcon />} onClick={onClear} disabled={!canClear} variant="text" sx={{ alignSelf: 'flex-start' }}>
        New conversation
      </Button>

      <Box sx={{ mt: 'auto' }}>
        <Divider sx={{ mb: 2 }} />
        <Disclaimer compact sx={{ mb: 1.5 }} />
        {health?.ok && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block' }}>
            Index: {health.index.pages} pages · {health.index.chunks} chunks · built {formatDate(health.index.built_at)}
            <br />Answering with: {health.mode}
          </Typography>
        )}
      </Box>
    </Box>
  );
};

export default Sidebar;
