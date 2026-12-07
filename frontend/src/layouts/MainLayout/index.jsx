import { Outlet } from 'react-router-dom';
import { Box } from '@mui/material';
import { Footer, Header } from '../../components';

// Full-height shell: header, scrollable page area, footer.
const MainLayout = () => (
  <Box sx={{ height: '100dvh', display: 'flex', flexDirection: 'column' }}>
    <Header />
    <Box component="main" sx={{ flex: 1, minHeight: 0, overflow: 'auto' }}>
      <Outlet />
    </Box>
    <Footer />
  </Box>
);

export default MainLayout;
