import { Link } from "react-router";

export default function Message({ title }) {
  return (
    <main className="page">
      <h1>{title}</h1>
      <Link to="/">Back to the start</Link>
    </main>
  );
}
