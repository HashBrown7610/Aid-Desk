import { lazy, Suspense } from 'react';
import { Route, Routes } from 'react-router-dom';
import { LinearProgress } from '@mui/material';
import MainLayout from '../layouts/MainLayout';
import { ROUTES } from '../constants';

// Pages load on demand, so the chat screen doesn't ship the admin table's code.
const ChatPage = lazy(() => import('../pages/ChatPage'));
const AdminPage = lazy(() => import('../pages/AdminPage'));
const AboutPage = lazy(() => import('../pages/AboutPage'));
const NotFoundPage = lazy(() => import('../pages/NotFoundPage'));

const AppRoutes = () => (
  <Suspense fallback={<LinearProgress />}>
  <Routes>
    <Route element={<MainLayout />}>
      <Route path={ROUTES.CHAT} element={<ChatPage />} />
      <Route path={ROUTES.ADMIN} element={<AdminPage />} />
      <Route path={ROUTES.ABOUT} element={<AboutPage />} />
      <Route path="*" element={<NotFoundPage />} />
    </Route>
  </Routes>
  </Suspense>
);

export default AppRoutes;
