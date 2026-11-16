import { useState, useEffect, useRef, useCallback } from 'react';

/**
 * Custom React hook for live WebSocket telemetry stream.
 * Automatically handles reconnection and JSON decoding.
 */
export const useWebSocket = (url) => {
  const [lastMessage, setLastMessage] = useState(null);
  const [status, setStatus] = useState('connecting'); // 'connecting' | 'connected' | 'disconnected'
  const wsRef = useRef(null);
  const reconnectTimeoutRef = useRef(null);
  const backoffRef = useRef(1000);

  const connect = useCallback(() => {
    // If running in browser, determine proper ws URL
    const targetUrl = url || (
      import.meta.env.VITE_WS_URL ||
      (window.location.protocol === 'https:'
        ? `wss://${window.location.host}/ws/telemetry`
        : `ws://${window.location.hostname}:8000/ws/telemetry`)
    );

    try {
      const ws = new WebSocket(targetUrl);
      wsRef.current = ws;

      ws.onopen = () => {
        setStatus('connected');
        backoffRef.current = 1000;
        console.log('[*] Connected to TEQ CityPulse WebSocket backend.');
      };

      ws.onmessage = (event) => {
        try {
          const parsed = JSON.parse(event.data);
          setLastMessage(parsed);
        } catch (e) {
          console.warn('[!] Non-JSON WebSocket payload:', event.data);
        }
      };

      ws.onclose = () => {
        setStatus('disconnected');
        // Exponential backoff up to 10 seconds
        const delay = Math.min(backoffRef.current * 1.5, 10000);
        backoffRef.current = delay;
        reconnectTimeoutRef.current = setTimeout(connect, delay);
      };

      ws.onerror = (err) => {
        console.warn('[!] WebSocket connection attempt error:', err);
        ws.close();
      };
    } catch (err) {
      setStatus('disconnected');
      reconnectTimeoutRef.current = setTimeout(connect, 3000);
    }
  }, [url]);

  useEffect(() => {
    connect();

    return () => {
      if (reconnectTimeoutRef.current) {
        clearTimeout(reconnectTimeoutRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [connect]);

  const sendMessage = useCallback((msg) => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send(typeof msg === 'string' ? msg : JSON.stringify(msg));
    }
  }, []);

  return { lastMessage, status, sendMessage };
};
