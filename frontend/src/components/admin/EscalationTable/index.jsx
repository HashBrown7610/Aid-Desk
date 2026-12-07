import { Button, Chip, Paper, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, Typography } from '@mui/material';
import CheckCircleIcon from '@mui/icons-material/CheckCircle';
import { HANDOFF_REASONS } from '../../../constants';
import { formatDateTime } from '../../../utils';

const REASON_COLORS = { low_retrieval: 'warning', model_unsure: 'warning', account_specific: 'info', thumbs_down: 'error',
  llm_unavailable: 'default' };

const EscalationTable = ({ rows, onEdit }) => (
  <TableContainer component={Paper} variant="outlined">
    <Table size="small">
      <TableHead>
        <TableRow>
          <TableCell>When</TableCell>
          <TableCell>Question</TableCell>
          <TableCell>Why escalated</TableCell>
          <TableCell align="right">Best match</TableCell>
          <TableCell>Staff note</TableCell>
          <TableCell align="right">Action</TableCell>
        </TableRow>
      </TableHead>
      <TableBody>
        {rows.map((r) => (
          <TableRow key={r.id} hover sx={{ opacity: r.resolved ? 0.55 : 1 }}>
            <TableCell sx={{ whiteSpace: 'nowrap' }}>{formatDateTime(r.ts)}</TableCell>
            <TableCell sx={{ maxWidth: 380 }}>{r.question}</TableCell>
            <TableCell>
              <Chip size="small" variant="outlined" color={REASON_COLORS[r.reason] || 'default'}
                label={HANDOFF_REASONS[r.reason] || r.reason || 'Handoff'} />
            </TableCell>
            <TableCell align="right">{r.top_score?.toFixed(2) ?? '–'}</TableCell>
            <TableCell sx={{ maxWidth: 240 }}>
              <Typography variant="body2" color="text.secondary" noWrap>{r.staff_note || '—'}</Typography>
            </TableCell>
            <TableCell align="right">
              {r.resolved ? (
                <Button size="small" startIcon={<CheckCircleIcon color="success" />} onClick={() => onEdit(r)}>Resolved</Button>
              ) : (
                <Button size="small" variant="outlined" onClick={() => onEdit(r)}>Review</Button>
              )}
            </TableCell>
          </TableRow>
        ))}
      </TableBody>
    </Table>
  </TableContainer>
);

export default EscalationTable;
