import { Box, Typography } from '@mui/material';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

const YEAR = new Date().getFullYear();

const Footer = () => (
  <Box component="footer" sx={{ display: { xs: 'none', sm: 'block' }, py: 1.25, px: 2, borderTop: `1px solid ${colors.border}`, bgcolor: colors.surface, textAlign: 'center' }}>
    <Typography variant="caption" color="text.secondary">
      {STRINGS.footer} · © {YEAR} Hashim Khan
    </Typography>
  </Box>
);

export default Footer;
