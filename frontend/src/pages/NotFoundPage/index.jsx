import { Link as RouterLink } from 'react-router-dom';
import { Button } from '@mui/material';
import SearchOffIcon from '@mui/icons-material/SearchOff';
import { EmptyState } from '../../components';
import { ROUTES } from '../../constants';

const NotFoundPage = () => (
  <EmptyState icon={SearchOffIcon} title="Page not found" body="That page doesn't exist."
    action={<Button variant="contained" component={RouterLink} to={ROUTES.CHAT}>Back to AidDesk</Button>} />
);

export default NotFoundPage;
