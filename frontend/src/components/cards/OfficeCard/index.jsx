import { Box, Paper, Typography } from '@mui/material';
import ContactButtons from '../../buttons/ContactButtons';

// Shared shell for handoff and referral cards: coloured edge, icon, title, office details, actions.
const OfficeCard = ({ icon: Icon, accent, background, eyebrow, title, body, office, primaryLabel, buttonColor }) => (
  <Paper
    variant="outlined"
    sx={{ mt: 1.5, p: 2, borderRadius: 2, borderLeft: `4px solid ${accent}`, bgcolor: background }}
  >
    <Box sx={{ display: 'flex', gap: 1.5 }}>
      <Icon sx={{ color: accent, mt: 0.25 }} />
      <Box sx={{ minWidth: 0 }}>
        {eyebrow && (
          <Typography variant="overline" sx={{ color: accent, fontWeight: 700, lineHeight: 1.6 }}>
            {eyebrow}
          </Typography>
        )}
        <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>{title}</Typography>
        {body && <Typography variant="body2" color="text.secondary">{body}</Typography>}
        {office.location && (
          <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 0.5 }}>
            {office.location}
          </Typography>
        )}
        <ContactButtons office={office} primaryLabel={primaryLabel} color={buttonColor} />
      </Box>
    </Box>
  </Paper>
);

export default OfficeCard;
