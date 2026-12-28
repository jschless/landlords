import Effect from "./Effect";
import Hand from "./Hand";
import History from "./History";
import HowToPlay from "./HowToPlay";
import Player from "./Player";
import Result from "./Result";
import { Cards } from "./Card";
import Countdown from "./Countdown";

/** The round to show: the current one or, if it hasn't begun, the one that just ended. */
function visibleRound({ rounds }) {
  const current = rounds.at(-1);
  return current.length === 0 && rounds.length > 1 ? rounds.at(-2) : current;
}

function status({ phase, players, current, my_turn, leading }) {
  if (phase === "over") return "Game over";
  if (my_turn) {
    if (phase === "bidding") return "Your turn to bid";
    return leading ? "Your turn: lead anything" : "Your turn: beat it or pass";
  }
  const verb = phase === "bidding" ? "bid" : "play";
  return `Waiting for ${players[current].name} to ${verb}`;
}

export default function Table({ state, send }) {
  const { you, phase, landlord } = state;
  const round = visibleRound(state);
  const lastTurn = (seat) => round.findLast((turn) => turn.seat === seat);
  const me = state.players[you];

  // Play goes round to the right, so the next player sits on the right.
  const player = (seat, side) => (
    <Player
      player={state.players[seat]}
      side={side}
      phase={phase}
      isLandlord={seat === landlord}
      isCurrent={seat === state.current}
      lastTurn={lastTurn(seat)}
    />
  );

  return (
    <main className="table">
      <header>
        <span>Game {state.room}</span>
        {landlord !== null && (
          <>
            <span className="bottom-cards">
              Landlord&rsquo;s extra cards <Cards cards={state.bottom} />
            </span>
            <span>
              Stakes <strong>{state.stakes}</strong>
            </span>
          </>
        )}
      </header>

      {player((you + 2) % 3, "left")}
      {player((you + 1) % 3, "right")}

      <section className="centre">
        <p className={state.my_turn ? "status mine" : "status"}>
          {status(state)}
          <Countdown seconds={state.seconds_left} state={state} />
        </p>
        {me.autopilot && (
          <p>
            A robot is playing for you.{" "}
            <button className="primary" onClick={() => send("resume")}>
              I&rsquo;m back
            </button>
          </p>
        )}
        {phase === "over" && (
          <Result state={state} onNext={() => send("next_game")} />
        )}
      </section>

      {player(you, "me")}
      <Hand state={state} send={send} />

      <footer>
        <History state={state} />
        <HowToPlay />
      </footer>
      <Effect rounds={state.rounds} />
    </main>
  );
}
