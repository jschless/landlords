import { PlayedCards } from "./Card";

export default function History({ state }) {
  const rounds = state.rounds.filter((round) => round.length > 0);
  if (rounds.length === 0) return null;
  return (
    <details>
      <summary>Round history</summary>
      <ol className="history">
        {rounds.map((round, index) => (
          <li key={index}>
            {round.map(({ seat, play }, turn) => (
              <div key={turn}>
                <span>{state.players[seat].name}</span>
                {play ? <PlayedCards play={play} /> : <em>passed</em>}
              </div>
            ))}
          </li>
        ))}
      </ol>
    </details>
  );
}
