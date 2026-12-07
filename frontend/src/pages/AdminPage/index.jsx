import { useCallback, useMemo, useState } from 'react';
import { Alert, Box, Button, Container, FormControlLabel, Stack, Switch, Typography } from '@mui/material';
import RefreshIcon from '@mui/icons-material/Refresh';
import { EmptyState, EscalationTable, PasswordGate, StaffNoteModal, StatsRow } from '../../components';
import { useAdminAuth, useApi } from '../../hooks';
import { adminService, getErrorMessage } from '../../services';

const needsStaff = (r) => r.status === 'handoff' || r.feedback === 0 || r.reason === 'account_specific';

const Dashboard = ({ password }) => {
  const fetcher = useCallback(() => adminService.getInteractions(password), [password]);
  const { data, loading, error, reload } = useApi(fetcher);
  const [showResolved, setShowResolved] = useState(false);
  const [editing, setEditing] = useState(null);
  const [saving, setSaving] = useState(false);
  const [saveError, setSaveError] = useState('');

  const queue = useMemo(
    () => (data?.rows || []).filter(needsStaff).filter((r) => showResolved || !r.resolved),
    [data, showResolved],
  );

  const save = async (payload) => {
    setSaving(true);
    setSaveError('');
    try {
      await adminService.updateInteraction(password, editing.id, payload);
      setEditing(null);
      reload();
    } catch (e) {
      setSaveError(getErrorMessage(e));
    } finally {
      setSaving(false);
    }
  };

  if (error) return <Alert severity="error">{error}</Alert>;
  if (!data) return loading ? null : <EmptyState title="No data" />;

  return (
    <Stack spacing={3}>
      <StatsRow stats={data.stats} />
      <Box>
        <Stack direction="row" sx={{ alignItems: 'center', justifyContent: 'space-between', mb: 1.5, flexWrap: 'wrap', gap: 1 }}>
          <Typography variant="h6">Needs staff follow-up</Typography>
          <Stack direction="row" sx={{ alignItems: 'center', gap: 1 }}>
            <FormControlLabel label="Show resolved"
              control={<Switch size="small" checked={showResolved} onChange={(e) => setShowResolved(e.target.checked)} />} />
            <Button startIcon={<RefreshIcon />} onClick={reload}>Refresh</Button>
          </Stack>
        </Stack>
        {saveError && <Alert severity="error" sx={{ mb: 1.5 }}>{saveError}</Alert>}
        {queue.length ? (
          <EscalationTable rows={queue} onEdit={setEditing} />
        ) : (
          <EmptyState title="Queue is clear" body="Questions AidDesk couldn't answer, account-specific questions and thumbs-down answers show up here." />
        )}
        <Typography variant="caption" color="text.secondary" sx={{ display: 'block', mt: 1 }}>
          Tip: questions that keep landing here are the pages to add to <code>backend/sources.yaml</code>.
        </Typography>
      </Box>
      <StaffNoteModal key={editing?.id ?? 'none'} row={editing} open={Boolean(editing)} saving={saving} onClose={() => setEditing(null)} onSave={save} />
    </Stack>
  );
};

const AdminPage = () => {
  const { password, status, error, login } = useAdminAuth();

  return (
    <Container maxWidth="lg" sx={{ py: 4 }}>
      <Typography variant="h4">Staff escalation log</Typography>
      <Typography color="text.secondary" sx={{ mb: 3 }}>
        A demo of the hand-off queue. Questions are stored redacted, and the app holds no student records.
      </Typography>
      {status === 'locked' && <PasswordGate onLogin={login} error={error} />}
      {status === 'ok' && <Dashboard password={password} />}
    </Container>
  );
};

export default AdminPage;
