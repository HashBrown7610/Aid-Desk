import { Box, Link, Stack, Typography } from '@mui/material';
import LinkIcon from '@mui/icons-material/Link';
import { STRINGS } from '../../../constants';
import { colors } from '../../../theme';

const hostPath = (url) => {
  try {
    const u = new URL(url);
    return u.hostname.replace(/^www\./, '');
  } catch {
    return url;
  }
};

const SourceList = ({ citations }) => {
  if (!citations?.length) return null;
  return (
    <Box sx={{ mt: 1.5, pt: 1.5, borderTop: `1px dashed ${colors.border}` }}>
      <Typography variant="caption" sx={{ fontWeight: 700, color: 'text.secondary', textTransform: 'uppercase', letterSpacing: '.06em' }}>
        {STRINGS.sources}
      </Typography>
      <Stack spacing={0.75} sx={{ mt: 0.75 }}>
        {citations.map((c) => (
          <Link key={c.n} href={c.url} target="_blank" rel="noopener noreferrer" underline="none"
            sx={{ display: 'flex', alignItems: 'center', gap: 1, p: 1, borderRadius: 1.5,
              border: `1px solid ${colors.border}`, color: 'text.primary', '&:hover': { borderColor: colors.primary } }}>
            <Box sx={{ minWidth: 22, height: 22, borderRadius: 1, display: 'grid', placeItems: 'center',
              fontSize: 12, fontWeight: 700, bgcolor: colors.primaryLight, color: colors.primaryDark }}>
              {c.n}
            </Box>
            <Box sx={{ minWidth: 0 }}>
              <Typography variant="body2" sx={{ fontWeight: 600 }} noWrap>{c.title}</Typography>
              <Typography variant="caption" color="text.secondary" noWrap sx={{ display: 'flex', alignItems: 'center', gap: 0.5 }}>
                <LinkIcon sx={{ fontSize: 14 }} /> {hostPath(c.url)}
              </Typography>
            </Box>
          </Link>
        ))}
      </Stack>
    </Box>
  );
};

export default SourceList;
