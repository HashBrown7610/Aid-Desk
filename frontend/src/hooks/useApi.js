import { useCallback, useEffect, useState } from 'react';
import { getErrorMessage } from '../services';

// Generic "load on mount" hook: const { data, loading, error, reload } = useApi(fn)
// Pass a stable function (a service method, or one wrapped in useCallback).
const useApi = (fetcher) => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const run = useCallback(
    () =>
      fetcher()
        .then((d) => {
          setData(d);
          setError(null);
        })
        .catch((e) => setError(getErrorMessage(e)))
        .finally(() => setLoading(false)),
    [fetcher],
  );

  useEffect(() => {
    run();
  }, [run]);

  const reload = useCallback(() => {
    setLoading(true);
    return run();
  }, [run]);

  return { data, loading, error, reload };
};

export default useApi;
