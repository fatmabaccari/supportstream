import { useCallback, useEffect, useRef, useState } from "react";

export function usePolling(fetcher, deps = [], intervalMs = 10000) {
  const [state, setState] = useState({ data: null, error: null, loading: true, updatedAt: null });
  const fetchRef = useRef(fetcher);
  const token = useRef(0);

  useEffect(() => {
    fetchRef.current = fetcher;
  });

  const load = useCallback(async () => {
    const mine = ++token.current;
    try {
      const data = await fetchRef.current();
      if (mine === token.current) setState({ data, error: null, loading: false, updatedAt: new Date() });
    } catch {
      if (mine === token.current) setState((s) => ({ ...s, error: "Unable to load data.", loading: false }));
    }
  }, []);

  useEffect(() => {
    const counter = token;
    const first = setTimeout(() => {
      setState((s) => ({ ...s, loading: true }));
      load();
    }, 0);
    const id = setInterval(() => { if (!document.hidden) load(); }, intervalMs);
    return () => {
      counter.current++;
      clearTimeout(first);
      clearInterval(id);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { ...state, refresh: load };
}