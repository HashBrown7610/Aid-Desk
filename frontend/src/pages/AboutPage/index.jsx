import { Box, Card, CardContent, Container, Stack, Typography } from '@mui/material';
import ManageSearchIcon from '@mui/icons-material/ManageSearch';
import VerifiedOutlinedIcon from '@mui/icons-material/VerifiedOutlined';
import SupportAgentOutlinedIcon from '@mui/icons-material/SupportAgentOutlined';
import AltRouteIcon from '@mui/icons-material/AltRoute';
import ShieldOutlinedIcon from '@mui/icons-material/ShieldOutlined';
import { Disclaimer } from '../../components';

const STEPS = [
  { icon: ShieldOutlinedIcon, title: 'Privacy first', body: 'Anything that looks like an SSN, student ID, email or phone number is removed before the question is processed or logged.' },
  { icon: AltRouteIcon, title: 'Right office', body: 'Visa, transcript and billing questions go straight to ISS, the Registrar or Student Accounts, with their contact details.' },
  { icon: ManageSearchIcon, title: 'Search official pages', body: "The question is matched against an index of DePaul's public financial aid pages (FAFSA, deadlines, documents, enrollment, disbursement)." },
  { icon: VerifiedOutlinedIcon, title: 'Two confidence checks', body: 'The match must be strong and actually cover the question, then the answer must be grounded in and cited to those pages.' },
  { icon: SupportAgentOutlinedIcon, title: 'Hand off, never guess', body: 'If either check fails, or the question needs a student’s own record, AidDesk points to Financial Aid staff and logs it for follow-up.' },
];

const AboutPage = () => (
  <Container maxWidth="md" sx={{ py: 5 }}>
    <Typography variant="h4">How AidDesk works</Typography>
    <Typography color="text.secondary" sx={{ mt: 1, mb: 3 }}>
      AidDesk handles the Tier 1 questions a peer financial assistant answers every day, and knows when to pass a
      student to a person. It's built with React, FastAPI, LangChain, FAISS and FastEmbed.
    </Typography>
    <Stack spacing={1.5}>
      {STEPS.map(({ icon: Icon, title, body }, i) => (
        <Card key={title}>
          <CardContent sx={{ display: 'flex', gap: 2 }}>
            <Box sx={{ width: 40, height: 40, borderRadius: 2, display: 'grid', placeItems: 'center', bgcolor: 'primary.light', color: 'primary.dark', flexShrink: 0 }}>
              <Icon />
            </Box>
            <Box>
              <Typography variant="subtitle1" sx={{ fontWeight: 700 }}>{i + 1}. {title}</Typography>
              <Typography variant="body2" color="text.secondary">{body}</Typography>
            </Box>
          </CardContent>
        </Card>
      ))}
    </Stack>
    <Disclaimer sx={{ mt: 3 }} />
  </Container>
);

export default AboutPage;
