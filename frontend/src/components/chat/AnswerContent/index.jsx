import { Box, Link } from '@mui/material';
import ReactMarkdown from 'react-markdown';
import { isCitationLabel, linkCitations } from '../../../utils';
import { colors } from '../../../theme';

// Renders the answer's markdown and turns [n] markers into small chips linking to the source.
const CitationLink = ({ href, children }) => {
  if (isCitationLabel(children)) {
    const n = String(children).replace(/[[\]]/g, '');
    return (
      <Box
        component="a" href={href} target="_blank" rel="noopener noreferrer" title={`Source ${n}`}
        sx={{
          display: 'inline-flex', alignItems: 'center', justifyContent: 'center',
          minWidth: 18, height: 18, px: 0.5, mx: 0.25, borderRadius: 1, fontSize: 11, fontWeight: 700,
          verticalAlign: 'text-top', textDecoration: 'none',
          bgcolor: colors.primaryLight, color: colors.primaryDark, '&:hover': { bgcolor: colors.primary, color: '#fff' },
        }}
      >
        {n}
      </Box>
    );
  }
  return <Link href={href} target="_blank" rel="noopener noreferrer">{children}</Link>;
};

const AnswerContent = ({ text, citations }) => (
  <Box sx={{ '& p': { my: 0.75 }, '& ul, & ol': { pl: 2.5, my: 0.75 }, '& li': { mb: 0.5 }, lineHeight: 1.6 }}>
    <ReactMarkdown components={{ a: CitationLink }}>{linkCitations(text, citations)}</ReactMarkdown>
  </Box>
);

export default AnswerContent;
