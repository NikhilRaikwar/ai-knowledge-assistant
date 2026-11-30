import { useFocusEffect } from "expo-router";
import { useCallback, useRef, useState } from "react";

export function useResource<T>(request: () => Promise<T>) {
  const latest = useRef(0);
  const [data, setData] = useState<T | null>(null);
  const [loaded, setLoaded] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async (showRefresh = false) => {
    const requestId = ++latest.current;
    if (showRefresh) setRefreshing(true);
    try {
      const next = await request();
      if (requestId !== latest.current) return;
      setData(next);
      setError(null);
    } catch (err) {
      if (requestId !== latest.current) return;
      setError(err instanceof Error ? err.message : "Please try again.");
    } finally {
      if (requestId === latest.current) {
        setLoaded(true);
        setRefreshing(false);
      }
    }
  }, [request]);

  useFocusEffect(useCallback(() => {
    void load();
    return () => { latest.current++; };
  }, [load]));

  return { data, setData, loading: !loaded, refreshing, error, load };
}
