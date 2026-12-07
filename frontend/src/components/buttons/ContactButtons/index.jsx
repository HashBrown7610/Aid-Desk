import { Button, Stack } from '@mui/material';
import PhoneOutlinedIcon from '@mui/icons-material/PhoneOutlined';
import MailOutlineIcon from "@mui/icons-material/MailOutlined";
import OpenInNewIcon from '@mui/icons-material/OpenInNew';
import SupportAgentOutlinedIcon from '@mui/icons-material/SupportAgentOutlined';
import { STRINGS } from '../../../constants';

// primaryLabel is the main call to action (opens the office's page)
const ContactButtons = ({ office, primaryLabel = 'Visit office page', color = 'primary' }) => (
  <Stack direction="row" sx={{ flexWrap: 'wrap', gap: 1, mt: 1.5 }}>
    <Button variant="contained" color={color} size="small" endIcon={<OpenInNewIcon />}
      href={office.url} target="_blank" rel="noopener noreferrer">
      {primaryLabel}
    </Button>
    {office.portal && (
      <Button variant="outlined" color={color} size="small" startIcon={<SupportAgentOutlinedIcon />}
        href={office.portal} target="_blank" rel="noopener noreferrer">
        {STRINGS.supportRequest}
      </Button>
    )}
    {office.phone && (
      <Button variant="outlined" color={color} size="small" startIcon={<PhoneOutlinedIcon />}
        href={`tel:${office.phone.replace(/[^\d+]/g, '')}`}>
        {office.phone}
      </Button>
    )}
    {office.email && (
      <Button variant="outlined" color={color} size="small" startIcon={<MailOutlineIcon />}
        href={`mailto:${office.email}`}>
        {office.email}
      </Button>
    )}
  </Stack>
);

export default ContactButtons;
