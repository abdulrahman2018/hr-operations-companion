import { useEffect, useRef } from "react";
import { createClient } from "@supabase/supabase-js";

/**
 * Subscribe to relevant Supabase Realtime changes for the signed-in user.
 * Events are hints only — onChange should refetch authoritative API data.
 * Falls back to polling when Realtime bootstrap fails.
 * Never surfaces API errors to the UI.
 */
export default function useRealtimeRefresh(tables, onChange, { enabled = true, pollSeconds = 30 } = {}) {
  const callbackRef = useRef(onChange);
  callbackRef.current = onChange;
  const seenRef = useRef(new Set());

  useEffect(() => {
    if (!enabled) return undefined;
    let cancelled = false;
    let client;
    let channel;
    let pollTimer;

    function emit(source, payload) {
      const key = `${source}:${payload?.table || ""}:${payload?.commit_timestamp || payload?.at || Date.now()}:${JSON.stringify(payload?.new?.id || payload?.old?.id || "")}`;
      if (seenRef.current.has(key)) return;
      seenRef.current.add(key);
      if (seenRef.current.size > 500) {
        seenRef.current = new Set(Array.from(seenRef.current).slice(-200));
      }
      try {
        callbackRef.current?.({ source, ...payload });
      } catch {
        /* ignore consumer errors */
      }
    }

    function startPolling(seconds) {
      if (pollTimer || cancelled) return;
      const wait = Math.max(10, Number(seconds) || pollSeconds || 30) * 1000;
      pollTimer = window.setInterval(() => emit("poll", { at: Date.now() }), wait);
    }

    async function quietBootstrap() {
      try {
        const response = await fetch("/api/realtime/bootstrap", { credentials: "include" });
        if (!response.ok) return null;
        const payload = await response.json().catch(() => null);
        if (!payload || payload.ok === false) return null;
        return payload.data || null;
      } catch {
        return null;
      }
    }

    async function start() {
      const boot = await quietBootstrap();
      const url = boot?.supabase_url;
      const anon = boot?.anon_key;
      const token = boot?.access_token;
      const allowed = boot?.tables;
      const watch = (tables || allowed || []).filter(Boolean);
      const seconds = boot?.poll_fallback_seconds || pollSeconds || 30;

      // Always keep a quiet poll so Super Admin never depends on Realtime alone.
      startPolling(seconds);

      if (!url || !anon || !token || cancelled) return;

      try {
        client = createClient(url, anon, {
          global: { headers: { Authorization: `Bearer ${token}` } },
          auth: { persistSession: false, autoRefreshToken: false },
        });
        await client.realtime.setAuth(token);

        channel = client.channel(`hr-ops-${Date.now()}`);
        watch.forEach((table) => {
          channel.on(
            "postgres_changes",
            { event: "*", schema: "public", table },
            (payload) => emit("realtime", { table, ...payload }),
          );
        });
        channel.subscribe((status) => {
          // Do not emit on SUBSCRIBED — that caused an extra dashboard reload and "Request failed" flashes.
          if (status === "CHANNEL_ERROR" || status === "TIMED_OUT" || status === "CLOSED") {
            startPolling(seconds);
          }
        });
      } catch {
        startPolling(seconds);
      }
    }

    start();
    return () => {
      cancelled = true;
      if (pollTimer) window.clearInterval(pollTimer);
      if (channel && client) {
        try {
          client.removeChannel(channel);
        } catch {
          /* ignore */
        }
      }
      if (client) {
        try {
          client.removeAllChannels();
        } catch {
          /* ignore */
        }
      }
    };
  }, [enabled, JSON.stringify(tables || []), pollSeconds]);
}
