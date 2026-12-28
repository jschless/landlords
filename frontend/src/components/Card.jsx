import { cardName } from "../cards";

export default function Card({ card }) {
  return (
    <img
      className="card"
      src={`/cards/${card}.png`}
      alt={cardName(card)}
      draggable="false"
    />
  );
}

export function Cards({ cards }) {
  return (
    <span className="cards">
      {cards.map((card, index) => (
        <Card key={index} card={card} />
      ))}
    </span>
  );
}

/** A play, with any kickers set slightly apart. */
export function PlayedCards({ play }) {
  return (
    <span className="played">
      <Cards cards={play.main} />
      {play.kickers.length > 0 && <Cards cards={play.kickers} />}
    </span>
  );
}
