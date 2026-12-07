const ROUTES = {
  CHAT: '/',
  ADMIN: '/staff',
  ABOUT: '/about',
};

export const NAV_LINKS = [
  { label: 'Ask AidDesk', to: ROUTES.CHAT },
  { label: 'Staff log', to: ROUTES.ADMIN },
  { label: 'About', to: ROUTES.ABOUT },
];

export default ROUTES;
