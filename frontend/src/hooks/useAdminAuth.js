import { useCallback, useEffect, useState } from 'react';
import { adminService } from '../services';

const KEY = 'aiddesk.staffPassword';

const readStored = () => {
  try {
    return sessionStorage.getItem(KEY) || '';
  } catch {
    return '';
  }
};

// Tries the stored password (or none, if the backend has no ADMIN_PASSWORD) on mount.
const useAdminAuth = () => {
  const [password, setPassword] = useState(readStored);
  const [status, setStatus] = useState('checking'); // checking | ok | locked
  const [error, setError] = useState('');

  const login = useCallback(async (pw) => {
    setError('');
    try {
      await adminService.check(pw);
      setPassword(pw);
      try { sessionStorage.setItem(KEY, pw); } catch { /* storage may be blocked */ }
      setStatus('ok');
      return true;
    } catch (e) {
      setStatus('locked');
      if (pw) setError(e?.response?.status === 401 ? 'Wrong password.' : 'Server not reachable.');
      return false;
    }
  }, []);

  useEffect(() => {
    const stored = readStored();
    adminService.check(stored)
      .then(() => setStatus('ok'))
      .catch(() => setStatus('locked'));
  }, []);

  return { password, status, error, login };
};

export default useAdminAuth;
