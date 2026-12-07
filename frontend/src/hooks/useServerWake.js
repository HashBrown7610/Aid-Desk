import { useEffect, useState } from 'react';
import { chatService, getErrorMessage } from '../services';

const WAKE_BANNER_AFTER_MS = 3000;

// Pings /api/health as soon as the page loads. The free backend host sleeps when idle, so
// this first request is what wakes it. If there's no answer within 3 s, `waking` turns on
// (the page shows a banner); `ready` turns on once health has answered, either way.
const useServerWake = () => {
  const [health, setHealth] = useState(null);
  const [error, setError] = useState(null);
  const [ready, setReady] = useState(false);
  const [slow, setSlow] = useState(false);

  useEffect(() => {
    let active = true;
    const timer = setTimeout(() => active && setSlow(true), WAKE_BANNER_AFTER_MS);
    chatService
      .getHealth()
      .then((h) => active && setHealth(h))
      .catch((e) => active && setError(getErrorMessage(e)))
      .finally(() => {
        clearTimeout(timer);
        if (active) setReady(true);
      });
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, []);

  return { health, error, ready, waking: slow && !ready };
};

export default useServerWake;
