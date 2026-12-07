import { Box, Typography } from '@mui/material';
import logo from '../../../assets/images/logo.svg';
import { STRINGS } from '../../../constants';

const Logo = ({ size = 36, showText = true }) => (
  <Box sx={{ display: 'flex', alignItems: 'center', gap: 1.25 }}>
    <Box component="img" src={logo} alt="" sx={{ width: size, height: size }} />
    {showText && (
      <Box>
        <Typography variant="h6" sx={{ lineHeight: 1.1, fontWeight: 800 }}>
          {STRINGS.appName}
        </Typography>
        <Typography variant="caption" color="text.secondary" sx={{ lineHeight: 1 }}>
          Unofficial demo
        </Typography>
      </Box>
    )}
  </Box>
);

export default Logo;
