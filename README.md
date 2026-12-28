# Landlords

Play dou dizhu ("fight the landlord") in the browser, with two friends or against
neural-network robots.

- Create a game and share the link, or start straight away against robots
- Drop out and come back: a robot covers for you, and your seat is kept
- Optional hints from the same networks the robots use
- Works on phones

## Run it

With Docker, `docker compose up --build`, then open <http://localhost:3000>.

For development you need [uv](https://docs.astral.sh/uv/) and Node 22:

```sh
cd backend && uv run uvicorn landlords.server:app --reload
cd frontend && npm install && npm run dev     # in another terminal
```

Everyone at a table needs their own browser profile, as a browser holds one seat per
game. To try a three-player game alone, use private windows.

## Test it

```sh
cd backend && uv run pytest && uv run ruff check .
cd frontend && npm test && npm run lint
```

## How it works

| Where | What |
|---|---|
| `backend/landlords/rules.py` | What counts as a play and what beats what. Used for people and robots alike. |
| `backend/landlords/game.py` | One table's state: dealing, bidding, playing, scoring. No networking. |
| `backend/landlords/room.py` | Seats, connections, turn timers and robots |
| `backend/landlords/protocol.py` | The messages a browser can send |
| `backend/landlords/ai/` | Encodes a game for the networks and picks a move |
| `backend/models/` | The networks, where they came from, and their license |
| `frontend/src/useRoom.js` | The connection to the server, including reconnecting |
| `frontend/src/components/` | The table |

The browser opens a WebSocket and joins with a random secret that it keeps. After every
change the server sends each player the whole table as they are allowed to see it, so
reconnecting takes nothing special.

Games are kept in memory. Restarting the backend ends them, and only one copy of it can
run at a time.

## Rules used

A random player flips one of their cards face up and bids first. Highest bid from 1 to 3 becomes the landlord. The flipped
card and the landlord's three extra cards stay visible until they are played. Bombs and the rocket double the stakes.
Each peasant wins or loses the stakes, and the landlord wins or loses twice that.
Straights and airplanes stop at the ace. There is no bonus for a "spring" (winning
before the other side plays a card).

## Deploy it

CI publishes images from `main` once the tests pass. You need a server with
[Docker](https://docs.docker.com/engine/install/) (1 GB of memory is plenty), ports 80 and
443 open, and a domain whose DNS A record points at the server. Then, on the server:

```sh
mkdir landlords && cd landlords
curl -O https://raw.githubusercontent.com/jschless/landlords/main/docker-compose.prod.yml
printf 'DOMAIN=example.com\nACME_EMAIL=you@example.com\n' > .env
docker compose -f docker-compose.prod.yml up -d
```

HTTPS certificates are fetched automatically, and new images are installed within five
minutes of being published. An update to the backend ends any games in progress.

## License

The networks in `backend/models/douzero_resnet` are GPL-3.0. See
[backend/models/README.md](backend/models/README.md).
