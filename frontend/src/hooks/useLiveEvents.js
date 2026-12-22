import { useEffect, useRef, useState } from 'react';
import { getWsAuthToken } from '../services/authSessionStore';
import { resolveWsMonitoringUrl } from '../services/monitoringService';

const listeners = new Set();
const statusListeners = new Set();

let socket = null;
let liveConnected = false;
let reconnectTimer = null;
let pingTimer = null;

function notifyStatus() {
  statusListeners.forEach((fn) => {
    try {
      fn(liveConnected);
    } catch {
      // Ignore subscriber errors
    }
  });
}

function clearTimers() {
  if (reconnectTimer) {
    window.clearTimeout(reconnectTimer);
    reconnectTimer = null;
  }
  if (pingTimer) {
    window.clearInterval(pingTimer);
    pingTimer = null;
  }
}

function ensureConnected() {
  if (typeof window === 'undefined' || typeof WebSocket === 'undefined') return;
  if (listeners.size === 0) return;
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
    return;
  }

  try {
    const ws = new WebSocket(resolveWsMonitoringUrl());
    socket = ws;

    ws.onopen = () => {
      liveConnected = true;
      notifyStatus();
      clearTimers();
      pingTimer = window.setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          try {
            ws.send('ping');
          } catch {
            // Ignore send errors
          }
        }
      }, 25000);
    };

    ws.onmessage = (evt) => {
      try {
        const msg = JSON.parse(evt.data);
        if (msg?.type === 'auth.required') {
          const token = getWsAuthToken();
          if (token && ws.readyState === WebSocket.OPEN) {
            ws.send(JSON.stringify({ type: 'auth', token }));
          }
          return;
        }
        listeners.forEach((fn) => {
          try {
            fn(msg);
          } catch {
            // Isolate listener failures
          }
        });
      } catch {
        // Ignore malformed frames
      }
    };

    ws.onerror = () => {
      liveConnected = false;
      notifyStatus();
    };

    ws.onclose = () => {
      if (socket === ws) {
        socket = null;
      }
      liveConnected = false;
      notifyStatus();
      clearTimers();
      if (listeners.size > 0 && typeof window !== 'undefined') {
        reconnectTimer = window.setTimeout(() => {
          ensureConnected();
        }, 3000);
      }
    };
  } catch {
    liveConnected = false;
  }
}

export function subscribeLiveEvents(handler, onStatusChange) {
  listeners.add(handler);
  if (onStatusChange) {
    statusListeners.add(onStatusChange);
  }
  ensureConnected();

  return () => {
    listeners.delete(handler);
    if (onStatusChange) {
      statusListeners.delete(onStatusChange);
    }
    if (listeners.size === 0) {
      clearTimers();
      if (socket) {
        try {
          socket.close();
        } catch {
          // Ignore close errors
        }
        socket = null;
      }
      liveConnected = false;
    }
  };
}

export function getLiveConnectionState() {
  return liveConnected;
}

export function useLiveEvents(onEvent) {
  const [connected, setConnected] = useState(getLiveConnectionState);
  const handlerRef = useRef(onEvent);

  useEffect(() => {
    handlerRef.current = onEvent;
  }, [onEvent]);

  useEffect(() => {
    const unsubscribe = subscribeLiveEvents(
      (msg) => {
        handlerRef.current?.(msg);
      },
      (nextStatus) => {
        setConnected(nextStatus);
      }
    );
    return unsubscribe;
  }, []);

  return { connected };
}
