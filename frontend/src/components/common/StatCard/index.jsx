import { Card, CardContent, Typography } from '@mui/material';

const StatCard = ({ label, value, hint }) => (
  <Card sx={{ flex: 1, minWidth: 160 }}>
    <CardContent>
      <Typography variant="body2" color="text.secondary">{label}</Typography>
      <Typography variant="h4" sx={{ mt: 0.5 }}>{value}</Typography>
      {hint && <Typography variant="caption" color="text.secondary">{hint}</Typography>}
    </CardContent>
  </Card>
);

export default StatCard;
