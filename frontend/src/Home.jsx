import { useState } from "react";
import { useNavigate } from "react-router";
import HowToPlay from "./components/HowToPlay";
import { load, save } from "./storage";

export default function Home() {
  const navigate = useNavigate();
  const [name, setName] = useState(load("playerName") ?? "");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  const create = async (solo) => {
    setBusy(true);
    setError(null);
    save("playerName", name.trim());
    try {
      const response = await fetch(`/backend/rooms?solo=${solo}`, {
        method: "POST",
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(body.detail ?? "Something went wrong on the server.");
      }
      navigate(`/game/${(await response.json()).room}`);
    } catch (error) {
      setError(
        error instanceof TypeError
          ? "Couldn't reach the server."
          : error.message,
      );
      setBusy(false);
    }
  };

  return (
    <main className="page">
      <h1>Dough Dizhu</h1>
      <p>
        Dou dizhu, or &ldquo;fight the landlord&rdquo;: a fast card game where
        two peasants team up against one landlord.
      </p>
      <label className="field">
        Your name
        <input
          value={name}
          maxLength={20}
          autoComplete="nickname"
          onChange={(event) => setName(event.target.value)}
        />
      </label>
      <div className="actions">
        <button
          className="primary"
          disabled={busy}
          onClick={() => create(true)}
        >
          Play against robots
        </button>
        <button disabled={busy} onClick={() => create(false)}>
          Play with friends
        </button>
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      <HowToPlay />
    </main>
  );
}
