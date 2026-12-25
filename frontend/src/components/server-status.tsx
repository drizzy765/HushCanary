"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { probeHealth } from "@/lib/api";
import type { ServerState } from "@/lib/types";

type ServerStatusValue = {
  state: ServerState;
  retry: () => void;
};

const ServerStatusContext = createContext<ServerStatusValue>({
  state: "checking",
  retry: () => undefined,
});

const POLL_MS = 60_000;

export function ServerStatusProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<ServerState>("checking");
  const [nonce, setNonce] = useState(0);

  const retry = useCallback(() => {
    setState("checking");
    setNonce((value) => value + 1);
  }, []);

  useEffect(() => {
    let cancelled = false;
    let delay = 3000;
    const started = Date.now();
    let timer: ReturnType<typeof setTimeout> | undefined;
    let pollTimer: ReturnType<typeof setTimeout> | undefined;

    function clearTimers() {
      if (timer) clearTimeout(timer);
      if (pollTimer) clearTimeout(pollTimer);
      timer = undefined;
      pollTimer = undefined;
    }

    async function pollHealth() {
      if (cancelled) return;
      if (document.hidden) {
        pollTimer = setTimeout(() => {
          void pollHealth();
        }, POLL_MS);
        return;
      }
      const health = await probeHealth(4000);
      if (cancelled) return;
      if (health) {
        setState("awake");
        pollTimer = setTimeout(() => {
          void pollHealth();
        }, POLL_MS);
        return;
      }
      setState("waking");
      delay = 3000;
      void tick();
    }

    async function tick() {
      const health = await probeHealth(2000);
      if (cancelled) return;
      if (health) {
        setState("awake");
        pollTimer = setTimeout(() => {
          void pollHealth();
        }, POLL_MS);
        return;
      }
      if (Date.now() - started >= 90_000) {
        setState("unreachable");
        pollTimer = setTimeout(() => {
          void pollHealth();
        }, POLL_MS);
        return;
      }
      setState((current) => (current === "checking" ? "waking" : current === "awake" ? "awake" : "waking"));
      timer = setTimeout(() => {
        delay = Math.min(6000, delay + 1000);
        void tick();
      }, delay);
    }

    const wakeTimer = setTimeout(() => {
      setState((current) => (current === "checking" ? "waking" : current));
    }, 2000);

    const onVisibility = () => {
      if (document.hidden || cancelled) return;
      clearTimers();
      void pollHealth();
    };

    document.addEventListener("visibilitychange", onVisibility);
    void tick();
    return () => {
      cancelled = true;
      clearTimeout(wakeTimer);
      clearTimers();
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [nonce]);

  const value = useMemo(() => ({ state, retry }), [state, retry]);
  return (
    <ServerStatusContext.Provider value={value}>{children}</ServerStatusContext.Provider>
  );
}

export function useServerStatus() {
  return useContext(ServerStatusContext);
}

export function ServerWakePill({ compact = false }: { compact?: boolean }) {
  const { state, retry } = useServerStatus();
  const label =
    state === "awake"
      ? compact
        ? "awake"
        : "Demo server: awake"
      : state === "waking" || state === "checking"
        ? compact
          ? "waking"
          : "Demo server: waking"
        : compact
          ? "offline"
          : "Demo server: unreachable";

  return (
    <div className="wake-pill flex items-center gap-2 whitespace-nowrap rounded-full border border-hairline bg-white px-2.5 py-1 text-[12px] text-ink-2" data-state={state}>
      <span className="dot" aria-hidden="true" />
      <span className="label">{label}</span>
      {state === "unreachable" ? (
        <button
          type="button"
          className="text-[11px] text-ink-muted underline-offset-2 hover:underline"
          onClick={retry}
        >
          Retry
        </button>
      ) : null}
    </div>
  );
}
