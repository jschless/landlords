import { useEffect, useState } from "react";

/** Counts down between updates. Each new `state` restarts it at the server's number. */
export default function Countdown({ seconds, state }) {
  const [left, setLeft] = useState(seconds);

  useEffect(() => {
    setLeft(seconds);
    if (seconds === null) return;
    const start = Date.now();
    const timer = setInterval(() => {
      const elapsed = Math.floor((Date.now() - start) / 1000);
      setLeft(Math.max(0, seconds - elapsed));
    }, 250);
    return () => clearInterval(timer);
  }, [seconds, state]);

  if (left === null) return null;
  return <span className={left <= 10 ? "timer low" : "timer"}>{left}s</span>;
}
