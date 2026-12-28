import { useCallback, useEffect, useRef, useState } from "react";
import { load, playerToken } from "./storage";

const ALERT_DURATION = 4000;
const MAX_RETRY_DELAY = 10000;

const CLOSE_REASONS = {
  4001: "You opened this game in another tab.",
  4003: "This game is full.",
  4004: "This game doesn't exist, or it has ended.",
};

/** Stay connected to a room, reconnecting whenever the connection drops. */
export default function useRoom(roomId) {
  const [state, setState] = useState(null);
  const [alerts, setAlerts] = useState([]);
  const [connected, setConnected] = useState(false);
  const [closedBecause, setClosedBecause] = useState(null);
  const socketRef = useRef(null);

  useEffect(() => {
    let stopped = false;
    let retries = 0;
    let nextAlertId = 0;
    const timers = new Set();

    const later = (callback, delay) => {
      const timer = setTimeout(() => {
        timers.delete(timer);
        callback();
      }, delay);
      timers.add(timer);
    };

    const connect = () => {
      const scheme = window.location.protocol === "https:" ? "wss" : "ws";
      const socket = new WebSocket(
        `${scheme}://${window.location.host}/backend/ws/${roomId}`,
      );
      socketRef.current = socket;

      socket.onopen = () => {
        const name = load("playerName") || null;
        socket.send(
          JSON.stringify({ action: "join", token: playerToken(), name }),
        );
      };

      socket.onmessage = (event) => {
        if (stopped) return;
        const message = JSON.parse(event.data);
        if (message.action === "state") {
          retries = 0;
          setConnected(true);
          setState(message);
        } else if (message.action === "alert") {
          const alert = { ...message, id: nextAlertId++ };
          setAlerts((alerts) => [...alerts.slice(-3), alert]);
          later(
            () => setAlerts((alerts) => alerts.filter((a) => a !== alert)),
            ALERT_DURATION,
          );
        }
      };

      socket.onclose = ({ code }) => {
        if (stopped) return;
        setConnected(false);
        if (code >= 4000) {
          setClosedBecause(CLOSE_REASONS[code] ?? "The server hung up.");
        } else {
          later(connect, Math.min(500 * 2 ** retries++, MAX_RETRY_DELAY));
        }
      };
    };

    setState(null);
    setClosedBecause(null);
    connect();
    return () => {
      stopped = true;
      timers.forEach(clearTimeout);
      socketRef.current.close();
    };
  }, [roomId]);

  const send = useCallback((action, data) => {
    if (socketRef.current?.readyState === WebSocket.OPEN) {
      socketRef.current.send(JSON.stringify({ action, ...data }));
    }
  }, []);

  return { state, alerts, connected, closedBecause, send };
}
