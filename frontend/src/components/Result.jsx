export default function Result({ state, onNext }) {
  const { players, you, winner, landlord } = state;
  const landlordWon = winner === landlord;
  const iWon = landlordWon === (you === landlord);
  const waiting = players.filter((p) => !p.robot && p.present && !p.ready);

  return (
    <div className="result">
      <h2>{iWon ? "You win!" : "You lose"}</h2>
      <p>
        {landlordWon
          ? `${players[landlord].name} won as the landlord.`
          : `${players[winner].name} went out, so the peasants win.`}
      </p>
      <table>
        <tbody>
          {players.map(({ name, score, score_change }, seat) => (
            <tr key={seat}>
              <th scope="row">{name}</th>
              <td>{score_change > 0 ? `+${score_change}` : score_change}</td>
              <td>{score} total</td>
            </tr>
          ))}
        </tbody>
      </table>
      {players[you].ready ? (
        <p>Waiting for {waiting.map((p) => p.name).join(" and ")}</p>
      ) : (
        <button className="primary" onClick={onNext}>
          Next game
        </button>
      )}
    </div>
  );
}
