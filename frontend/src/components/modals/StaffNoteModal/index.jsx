import { useState } from 'react';
import { Button, Dialog, DialogActions, DialogContent, DialogTitle, FormControlLabel, Switch, TextField, Typography } from '@mui/material';

// Parent renders this with key={row.id}, so the fields start from the selected row.
const StaffNoteModal = ({ row, open, onClose, onSave, saving }) => {
  const [note, setNote] = useState(row?.staff_note || '');
  const [resolved, setResolved] = useState(Boolean(row?.resolved));

  return (
    <Dialog open={open} onClose={onClose} fullWidth maxWidth="sm">
      <DialogTitle sx={{ fontWeight: 700 }}>Review escalation</DialogTitle>
      <DialogContent>
        <Typography variant="body2" color="text.secondary">Student asked</Typography>
        <Typography sx={{ mb: 2, fontWeight: 500 }}>{row?.question}</Typography>
        <TextField label="Staff note" placeholder="e.g. Added the SAP appeal page to sources" multiline minRows={3}
          fullWidth value={note} onChange={(e) => setNote(e.target.value)} slotProps={{ htmlInput: { maxLength: 1000 } }} />
        <FormControlLabel sx={{ mt: 1 }} label="Mark as resolved"
          control={<Switch checked={resolved} onChange={(e) => setResolved(e.target.checked)} />} />
      </DialogContent>
      <DialogActions sx={{ px: 3, pb: 2 }}>
        <Button onClick={onClose}>Cancel</Button>
        <Button variant="contained" disabled={saving} onClick={() => onSave({ resolved, staff_note: note })}>Save</Button>
      </DialogActions>
    </Dialog>
  );
};

export default StaffNoteModal;
