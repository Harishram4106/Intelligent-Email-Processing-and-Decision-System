import { useEffect, useRef, useCallback } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { useUIStore } from '@/store/useStore';
import { emailKeys } from '@/services/emailService';
import { metricsKeys } from '@/services/metricsService';
import type { WSEvent, Email, Metrics } from '@/types';

const WS_URL = `${location.protocol === 'https:' ? 'wss' : 'ws'}://${location.host}/ws`;
const RECONNECT_BASE_MS = 1_000;
const RECONNECT_MAX_MS = 30_000;
const RECONNECT_FACTOR = 1.5;

export function useWebSocket() {
  const qc = useQueryClient();
  const setWsConnected = useUIStore((s) => s.setWsConnected);
  const setGlobalError = useUIStore((s) => s.setGlobalError);

  const emailTimestamps = useRef<Map<string, string>>(new Map());

  const wsRef = useRef<WebSocket | null>(null);
  const retryMs = useRef<number>(RECONNECT_BASE_MS);
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const dead = useRef(false);

  const refetchAll = useCallback(() => {
    qc.invalidateQueries({ queryKey: emailKeys.all });
    qc.invalidateQueries({ queryKey: metricsKeys.data() });
  }, [qc]);

  const dispatch = useCallback(
    (event: WSEvent) => {
      switch (event.type) {
        case 'email_updated': {
          const incoming = event.payload as Email;
          const existing = emailTimestamps.current.get(incoming.id);
          if (existing && incoming.updated_at <= existing) return;
          emailTimestamps.current.set(incoming.id, incoming.updated_at);
          qc.setQueryData<Email>(emailKeys.detail(incoming.id), incoming);
          qc.invalidateQueries({ queryKey: emailKeys.lists() });
          break;
        }
        case 'metrics_updated': {
          const incoming = event.payload as Metrics;
          qc.setQueryData(metricsKeys.data(), incoming);
          break;
        }
        default:
          break;
      }
    },
    [qc],
  );

  const connect = useCallback(() => {
    if (dead.current) return;
    let ws: WebSocket;
    try {
      ws = new WebSocket(WS_URL);
    } catch {
      setWsConnected(false);
      return;
    }
    wsRef.current = ws;

    ws.onopen = () => {
      retryMs.current = RECONNECT_BASE_MS;
      setWsConnected(true);
      setGlobalError(null);
      refetchAll();
    };

    ws.onmessage = (e: MessageEvent<string>) => {
      try {
        const event = JSON.parse(e.data) as WSEvent;
        dispatch(event);
      } catch {
        /* ignore malformed */
      }
    };

    ws.onerror = () => {
      setWsConnected(false);
    };

    ws.onclose = () => {
      setWsConnected(false);
      if (dead.current) return;
      const delay = Math.min(retryMs.current, RECONNECT_MAX_MS);
      retryMs.current = Math.round(retryMs.current * RECONNECT_FACTOR);
      timerRef.current = setTimeout(connect, delay);
    };
  }, [dispatch, refetchAll, setGlobalError, setWsConnected]);

  useEffect(() => {
    dead.current = false;
    connect();
    return () => {
      dead.current = true;
      if (timerRef.current) clearTimeout(timerRef.current);
      wsRef.current?.close();
    };
  }, [connect]);
}
