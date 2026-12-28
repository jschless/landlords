import { useEffect, useState } from "react";
import { cardName, describePlay, idsFor, withIds } from "../cards";
import { load, save } from "../storage";
import { PlayedCards } from "./Card";

export default function Hand({ state, send }) {
  const { hand, my_turn, phase, bid, leading, hints } = state;
  const [selected, setSelected] = useState(new Set());
  const [showHints, setShowHints] = useState(load("showHints") !== "no");
  const cards = withIds(hand);
  const revealed = idsFor(state.players[state.you].revealed);
  const playing = my_turn && phase === "playing";

  // Forget the selection whenever the hand changes, whoever changed it.
  const handKey = hand.join();
  useEffect(() => setSelected(new Set()), [handKey]);

  const toggle = (id) =>
    setSelected((selected) => {
      const next = new Set(selected);
      if (!next.delete(id)) next.add(id);
      return next;
    });

  const toggleHints = () => {
    save("showHints", showHints ? "no" : "yes");
    setShowHints(!showHints);
  };

  const play = () =>
    send("play", {
      cards: cards.filter(({ id }) => selected.has(id)).map((c) => c.card),
    });

  return (
    <section className="hand" aria-label="Your hand">
      <div className="actions">
        {my_turn && phase === "bidding" && (
          <>
            <button onClick={() => send("bid", { bid: 0 })}>Pass</button>
            {[1, 2, 3]
              .filter((amount) => amount > bid)
              .map((amount) => (
                <button
                  key={amount}
                  className="primary"
                  onClick={() => send("bid", { bid: amount })}
                >
                  Bid {amount}
                </button>
              ))}
          </>
        )}
        {playing && (
          <>
            <button
              disabled={leading}
              onClick={() => send("play", { cards: [] })}
            >
              Pass
            </button>
            <button
              className="primary"
              disabled={selected.size === 0}
              onClick={play}
            >
              Play
            </button>
          </>
        )}
        {phase === "playing" && (
          <label>
            <input type="checkbox" checked={showHints} onChange={toggleHints} />
            Show hints
          </label>
        )}
      </div>

      {playing && showHints && hints.length > 0 && (
        <div className="hints">
          <span>Best first:</span>
          {hints.map((hint, index) => (
            <button
              key={index}
              title={describePlay(hint)}
              onClick={() =>
                setSelected(idsFor([...hint.main, ...hint.kickers]))
              }
            >
              <PlayedCards play={hint} />
            </button>
          ))}
        </div>
      )}

      <div className="fan">
        {cards.map(({ card, id }) => (
          <button
            key={id}
            className={revealed.has(id) ? "revealed" : undefined}
            title={revealed.has(id) ? "Others can see this card" : undefined}
            aria-label={cardName(card)}
            aria-pressed={selected.has(id)}
            onClick={() => toggle(id)}
          >
            <img src={`/cards/${card}.png`} alt="" draggable="false" />
          </button>
        ))}
      </div>
    </section>
  );
}
