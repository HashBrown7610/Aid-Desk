import { Stack } from '@mui/material';
import StatCard from '../../common/StatCard';

const StatsRow = ({ stats }) => (
  <Stack direction={{ xs: 'column', sm: 'row' }} spacing={2}>
    <StatCard label="Questions" value={stats.total} />
    <StatCard label="Answered with sources" value={stats.answered} hint={`${Math.round(stats.answered_rate * 100)}% of all questions`} />
    <StatCard label="Sent to staff" value={stats.sent_to_staff} hint={`${stats.open} still open`} />
    <StatCard label="Referred to other offices" value={stats.referred} />
  </Stack>
);

export default StatsRow;
