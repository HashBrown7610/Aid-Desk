import { Box, Typography } from '@mui/material';
import InboxOutlinedIcon from '@mui/icons-material/InboxOutlined';

const EmptyState = ({ icon: Icon = InboxOutlinedIcon, title, body, action }) => (
  <Box sx={{ textAlign: 'center', py: 8, px: 2, color: 'text.secondary' }}>
    <Icon sx={{ fontSize: 48, mb: 1, opacity: 0.6 }} />
    <Typography variant="h6" color="text.primary">{title}</Typography>
    {body && <Typography variant="body2" sx={{ mt: 0.5, maxWidth: 420, mx: 'auto' }}>{body}</Typography>}
    {action && <Box sx={{ mt: 2 }}>{action}</Box>}
  </Box>
);

export default EmptyState;
