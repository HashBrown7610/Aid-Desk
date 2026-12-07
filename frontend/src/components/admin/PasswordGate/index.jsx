import { useState } from 'react';
import { Alert, Box, Button, Card, CardContent, TextField, Typography } from '@mui/material';
import LockOutlinedIcon from '@mui/icons-material/LockOutlined';

const PasswordGate = ({ onLogin, error }) => {
  const [pw, setPw] = useState('');
  return (
    <Box sx={{ display: 'grid', placeItems: 'center', py: 10, px: 2 }}>
      <Card sx={{ width: '100%', maxWidth: 380 }}>
        <CardContent component="form" sx={{ p: 3 }} onSubmit={(e) => { e.preventDefault(); onLogin(pw); }}>
          <LockOutlinedIcon color="primary" />
          <Typography variant="h6" sx={{ mt: 1 }}>Staff log</Typography>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 2 }}>
            Enter the staff password to see escalated questions.
          </Typography>
          <TextField type="password" label="Password" fullWidth size="small" value={pw} autoFocus
            onChange={(e) => setPw(e.target.value)} />
          {error && <Alert severity="error" sx={{ mt: 1.5 }}>{error}</Alert>}
          <Button type="submit" variant="contained" fullWidth sx={{ mt: 2 }}>Unlock</Button>
        </CardContent>
      </Card>
    </Box>
  );
};

export default PasswordGate;
