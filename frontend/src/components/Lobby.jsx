import { useState } from "react";
import HowToPlay from "./HowToPlay";

export default function Lobby({ state, send }) {
  const [copied, setCopied] = useState(false);
  const here = state.players.filter((player) => player?.present).length;
  const missing = 3 - here;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
    } catch {
      window.prompt("Copy this link:", window.location.href);
    }
  };

  return (
    <main className="page">
      <h1>Game {state.room}</h1>
      <p>
        Waiting for {missing} more {missing === 1 ? "player" : "players"}. Send
        them this page&rsquo;s link.
      </p>
      <ol className="seats">
        {state.players.map((player, seat) => (
          <li key={seat}>
            {player ? player.name : <em>Empty seat</em>}
            {seat === state.you && " (you)"}
            {player && !player.present && " (disconnected)"}
          </li>
        ))}
      </ol>
      <div className="actions">
        <button className="primary" onClick={copy}>
          {copied ? "Copied!" : "Copy link"}
        </button>
        <button onClick={() => send("add_robots")}>
          Fill empty seats with robots
        </button>
      </div>
      <HowToPlay />
    </main>
  );
}
