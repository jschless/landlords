import { useParams } from "react-router";
import Lobby from "./components/Lobby";
import Message from "./components/Message";
import Table from "./components/Table";
import useRoom from "./useRoom";

export default function GamePage() {
  const { roomId } = useParams();
  const { state, alerts, connected, closedBecause, send } = useRoom(roomId);

  if (closedBecause) return <Message title={closedBecause} />;
  if (!state) return <Message title="Connecting…" />;

  return (
    <>
      <div className="alerts" role="status">
        {!connected && <p className="error">Connection lost. Reconnecting…</p>}
        {alerts.map(({ id, message, level }) => (
          <p key={id} className={level}>
            {message}
          </p>
        ))}
      </div>
      {state.phase === "lobby" ? (
        <Lobby state={state} send={send} />
      ) : (
        <Table state={state} send={send} />
      )}
    </>
  );
}
