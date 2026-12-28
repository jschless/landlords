import { describePlay } from "../cards";
import { Cards, PlayedCards } from "./Card";

function LastAction({ player, phase, lastTurn }) {
  if (phase === "bidding") {
    if (player.bid === null) return null;
    return <p>{player.bid ? `Bid ${player.bid}` : "Passed"}</p>;
  }
  if (!lastTurn) return null;
  if (!lastTurn.play) return <p>Passed</p>;
  return (
    <>
      <PlayedCards play={lastTurn.play} />
      <p>{describePlay(lastTurn.play)}</p>
    </>
  );
}

export default function Player({
  player,
  side,
  phase,
  isLandlord,
  isCurrent,
  lastTurn,
}) {
  const { name, card_count, score, present, autopilot, hand } = player;
  const classes = [
    "player",
    side,
    isLandlord && "landlord",
    isCurrent && "current",
  ];
  return (
    <section className={classes.filter(Boolean).join(" ")} aria-label={name}>
      <div className="info">
        <h2>{name}</h2>
        {phase !== "bidding" && <p>{isLandlord ? "Landlord" : "Peasant"}</p>}
        <p>
          {card_count} {card_count === 1 ? "card" : "cards"} · {score} points
        </p>
        {!present && <p className="warning">Disconnected</p>}
        {present && autopilot && <p className="warning">Away</p>}
      </div>
      <div className="last-action">
        <LastAction player={player} phase={phase} lastTurn={lastTurn} />
      </div>
      {phase === "over" && side !== "me" && hand.length > 0 && (
        <div className="leftover">
          <p>Left over</p>
          <Cards cards={hand} />
        </div>
      )}
    </section>
  );
}
