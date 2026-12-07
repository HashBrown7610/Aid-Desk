import { useState } from 'react';
import { Box, IconButton, InputBase, Paper, Typography } from '@mui/material';
import SendRoundedIcon from '@mui/icons-material/SendRounded';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

const MAX = 500;

// sendDisabled blocks sending but still lets people type (e.g. while the server wakes up)
const ChatInput = ({ onSend, disabled, sendDisabled }) => {
  const [value, setValue] = useState('');

  const submit = () => {
    if (!value.trim() || disabled || sendDisabled) return;
    onSend(value);
    setValue('');
  };

  return (
    <Box>
      <Paper variant="outlined" sx={{ display: 'flex', alignItems: 'flex-end', gap: 1, p: 1, pl: 2, borderRadius: 3,
        '&:focus-within': { borderColor: colors.primary, boxShadow: `0 0 0 3px ${colors.primaryLight}` } }}>
        <InputBase
          multiline maxRows={5} fullWidth value={value} placeholder={STRINGS.inputPlaceholder}
          slotProps={{ input: { maxLength: MAX, 'aria-label': 'Your question' } }}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
              e.preventDefault();
              submit();
            }
          }}
          sx={{ py: 0.75 }}
        />
        <IconButton color="primary" aria-label="Send" onClick={submit} disabled={disabled || sendDisabled || !value.trim()}
          sx={{ bgcolor: colors.primary, color: '#fff', '&:hover': { bgcolor: colors.primaryDark },
            '&.Mui-disabled': { bgcolor: colors.border, color: '#fff' } }}>
          <SendRoundedIcon fontSize="small" />
        </IconButton>
      </Paper>
      <Typography variant="caption" color="text.secondary" sx={{ display: 'block', textAlign: 'center', mt: 0.75 }}>
        {STRINGS.privacyNote}
      </Typography>
    </Box>
  );
};

export default ChatInput;
