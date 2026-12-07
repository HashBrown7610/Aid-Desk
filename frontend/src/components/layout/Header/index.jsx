import { useState } from 'react';
import { NavLink } from 'react-router-dom';
import { AppBar, Box, Button, IconButton, Menu, MenuItem, Toolbar } from '@mui/material';
import MenuIcon from '@mui/icons-material/Menu';
import Logo from '../../common/Logo';
import { NAV_LINKS } from '../../../constants';
import { colors } from '../../../theme';

const Header = () => {
  const [anchor, setAnchor] = useState(null);

  return (
    <AppBar position="static" elevation={0} color="inherit" sx={{ borderBottom: `1px solid ${colors.border}` }}>
      <Toolbar sx={{ gap: 2 }}>
        <Box component={NavLink} to="/" sx={{ textDecoration: 'none', color: 'inherit', flexGrow: 1 }}>
          <Logo />
        </Box>

        {/* desktop nav */}
        <Box sx={{ display: { xs: 'none', sm: 'flex' }, gap: 0.5 }}>
          {NAV_LINKS.map((l) => (
            <Button key={l.to} component={NavLink} to={l.to} end color="inherit"
              sx={{ color: 'text.secondary', '&.active': { color: colors.primary, bgcolor: colors.primaryLight } }}>
              {l.label}
            </Button>
          ))}
        </Box>

        {/* mobile nav */}
        <IconButton sx={{ display: { sm: 'none' } }} aria-label="Menu" onClick={(e) => setAnchor(e.currentTarget)}>
          <MenuIcon />
        </IconButton>
        <Menu anchorEl={anchor} open={Boolean(anchor)} onClose={() => setAnchor(null)}>
          {NAV_LINKS.map((l) => (
            <MenuItem key={l.to} component={NavLink} to={l.to} onClick={() => setAnchor(null)}>{l.label}</MenuItem>
          ))}
        </Menu>
      </Toolbar>
    </AppBar>
  );
};

export default Header;
