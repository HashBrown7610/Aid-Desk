import { Box, Chip, Stack, Typography } from '@mui/material';
import logo from '../../../assets/images/logo.svg';
import { STRINGS } from '../../../constants';

const WelcomePanel = ({ suggestions = [], onPick, disabled }) => (
  <Box sx={{ textAlign: 'center', maxWidth: 560, mx: 'auto', py: { xs: 4, md: 8 } }}>
    <Box component="img" src={logo} alt="" sx={{ width: 56, height: 56, mb: 2 }} />
    <Typography variant="h5">{STRINGS.welcomeTitle}</Typography>
    <Typography color="text.secondary" sx={{ mt: 1 }}>{STRINGS.welcomeBody}</Typography>
    <Stack direction="row" sx={{ flexWrap: 'wrap', justifyContent: 'center', gap: 1, mt: 3 }}>
      {suggestions.map((s) => (
        <Chip key={s.q} label={s.q} variant="outlined" clickable disabled={disabled} onClick={() => onPick(s.q)}
          sx={{ height: 'auto', py: 0.75, '& .MuiChip-label': { whiteSpace: 'normal' } }} />
      ))}
    </Stack>
  </Box>
);

export default WelcomePanel;
