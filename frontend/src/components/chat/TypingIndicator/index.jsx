import { Box, Typography, keyframes } from '@mui/material';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

const bounce = keyframes`0%,80%,100%{transform:translateY(0);opacity:.4}40%{transform:translateY(-4px);opacity:1}`;

const TypingIndicator = () => (
  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }} role="status">
    <Box sx={{ display: 'flex', gap: 0.5 }}>
      {[0, 1, 2].map((i) => (
        <Box key={i} sx={{ width: 7, height: 7, borderRadius: '50%', bgcolor: colors.primary,
          animation: `${bounce} 1.2s ${i * 0.15}s infinite ease-in-out` }} />
      ))}
    </Box>
    <Typography variant="body2" color="text.secondary">{STRINGS.thinking}</Typography>
  </Box>
);

export default TypingIndicator;
