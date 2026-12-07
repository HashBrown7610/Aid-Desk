import { Alert, AlertTitle } from '@mui/material';
import InfoOutlinedIcon from '@mui/icons-material/InfoOutlined';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

// compact = one line for tight spaces; full = title + body
const Disclaimer = ({ compact = false, sx }) => (
  <Alert
    icon={<InfoOutlinedIcon fontSize="small" />}
    severity="info"
    sx={{ bgcolor: colors.infoBg, color: colors.text, borderRadius: 2, '& .MuiAlert-icon': { color: colors.info }, ...sx }}
  >
    {!compact && <AlertTitle sx={{ fontWeight: 700 }}>{STRINGS.disclaimerTitle}</AlertTitle>}
    {compact ? <><strong>{STRINGS.disclaimerTitle}.</strong> Not affiliated with DePaul University.</> : STRINGS.disclaimer}
  </Alert>
);

export default Disclaimer;
