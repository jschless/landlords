import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import Table from "./Table";

const player = (name, extra) => ({
  name,
  robot: false,
  present: true,
  autopilot: false,
  ready: false,
  card_count: 3,
  bid: null,
  revealed: [],
  score: 0,
  score_change: 0,
  hand: null,
  ...extra,
});

const game = (extra) => ({
  room: "ABC123",
  phase: "playing",
  you: 0,
  players: [player("Me"), player("Next"), player("Previous")],
  hand: [5, 5, 9],
  current: 0,
  my_turn: true,
  leading: true,
  seconds_left: 30,
  hints: [],
  landlord: 0,
  bottom: [3, 4, 5],
  bid: 1,
  stakes: 1,
  rounds: [[]],
  winner: null,
  ...extra,
});

const single = (card) => ({
  kind: "single",
  length: 1,
  main: [card],
  kickers: [],
});

let send;
beforeEach(() => {
  send = vi.fn();
  localStorage.clear();
});
afterEach(cleanup);

const button = (name) => screen.getByRole("button", { name });

test("plays the selected cards", async () => {
  render(<Table state={game()} send={send} />);
  expect(button("Play").disabled).toBe(true);
  const [a, b] = screen.getAllByRole("button", { name: "5" });
  await userEvent.click(a);
  await userEvent.click(b);
  await userEvent.click(button("9"));
  await userEvent.click(button("9"));
  await userEvent.click(button("Play"));
  expect(send).toHaveBeenCalledWith("play", { cards: [5, 5] });
});

test("keeps the selection if a play is refused, and clears it once cards go", async () => {
  const { rerender } = render(<Table state={game()} send={send} />);
  await userEvent.click(button("9"));
  rerender(<Table state={game({ seconds_left: 20 })} send={send} />);
  expect(button("9").getAttribute("aria-pressed")).toBe("true");
  rerender(<Table state={game({ hand: [5, 9] })} send={send} />);
  expect(button("9").getAttribute("aria-pressed")).toBe("false");
});

test("can't pass when leading", async () => {
  const { rerender } = render(<Table state={game()} send={send} />);
  expect(button("Pass").disabled).toBe(true);
  rerender(<Table state={game({ leading: false })} send={send} />);
  await userEvent.click(button("Pass"));
  expect(send).toHaveBeenCalledWith("play", { cards: [] });
});

test("a hint selects its cards, and hints can be hidden", async () => {
  const hints = [{ kind: "pair", length: 1, main: [5, 5], kickers: [] }];
  render(<Table state={game({ hints })} send={send} />);
  await userEvent.click(screen.getByTitle("pair"));
  await userEvent.click(button("Play"));
  expect(send).toHaveBeenCalledWith("play", { cards: [5, 5] });
  await userEvent.click(screen.getByLabelText("Show hints"));
  expect(screen.queryByTitle("pair")).toBeNull();
});

test("only offers bids that raise", async () => {
  const state = game({ phase: "bidding", landlord: null, bid: 1 });
  render(<Table state={state} send={send} />);
  expect(screen.queryByRole("button", { name: "Bid 1" })).toBeNull();
  await userEvent.click(button("Bid 2"));
  expect(send).toHaveBeenCalledWith("bid", { bid: 2 });
});

test("shows the winning play and the result", async () => {
  const state = game({
    phase: "over",
    current: null,
    my_turn: false,
    hand: [5],
    winner: 1,
    seconds_left: null,
    players: [
      player("Me", { score: -2, score_change: -2, hand: [5] }),
      player("Next", { score: 1, score_change: 1, hand: [] }),
      player("Previous", { score: 1, score_change: 1, hand: [7] }),
    ],
    rounds: [[{ seat: 1, play: single(13) }]],
  });
  render(<Table state={state} send={send} />);
  screen.getByText("You lose");
  const winner = screen.getByRole("region", { name: "Next" });
  within(winner).getByAltText("king");
  await userEvent.click(button("Next game"));
  expect(send).toHaveBeenCalledWith("next_game");
});

test("shows which cards are face up", () => {
  const players = [
    player("Me", { revealed: [5] }),
    player("Next", { revealed: [13] }),
    player("Previous"),
  ];
  render(<Table state={game({ players })} send={send} />);
  const next = screen.getByRole("region", { name: "Next" });
  within(next).getByAltText("king");
  expect(screen.getAllByTitle("Others can see this card").length).toBe(1);
});

test("offers to take back control from the robot", async () => {
  const players = [
    player("Me", { autopilot: true }),
    player("Next"),
    player("Previous"),
  ];
  render(<Table state={game({ players })} send={send} />);
  await userEvent.click(button(/back/));
  expect(send).toHaveBeenCalledWith("resume");
});
