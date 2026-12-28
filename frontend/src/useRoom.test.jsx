import { act, renderHook } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import useRoom from "./useRoom";

let sockets;

class FakeSocket {
  static OPEN = 1;
  readyState = 1;
  sent = [];
  constructor(url) {
    this.url = url;
    sockets.push(this);
  }
  send(data) {
    this.sent.push(JSON.parse(data));
  }
  close() {}
  receive(message) {
    act(() => this.onmessage({ data: JSON.stringify(message) }));
  }
}

beforeEach(() => {
  sockets = [];
  vi.useFakeTimers();
  vi.stubGlobal("WebSocket", FakeSocket);
});
afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("reconnects with the same token after losing the connection", () => {
  const { result } = renderHook(() => useRoom("ABC"));
  act(() => sockets[0].onopen());
  sockets[0].receive({ action: "state", phase: "lobby" });
  expect(result.current.connected).toBe(true);

  act(() => sockets[0].onclose({ code: 1006 }));
  expect(result.current.connected).toBe(false);
  expect(result.current.state.phase).toBe("lobby");
  act(() => vi.advanceTimersByTime(500));
  act(() => sockets[1].onopen());
  expect(sockets[1].sent[0].token).toBe(sockets[0].sent[0].token);
  expect(sockets[0].sent[0].token.length).toBe(32);
});

test("gives up when the server says there's no point", () => {
  const { result } = renderHook(() => useRoom("ABC"));
  act(() => sockets[0].onclose({ code: 4003 }));
  act(() => vi.advanceTimersByTime(60000));
  expect(result.current.closedBecause).toMatch(/full/);
  expect(sockets.length).toBe(1);
});

test("each alert disappears on its own schedule", () => {
  const { result } = renderHook(() => useRoom("ABC"));
  sockets[0].receive({ action: "alert", message: "one", level: "info" });
  act(() => vi.advanceTimersByTime(3000));
  sockets[0].receive({ action: "alert", message: "two", level: "info" });
  act(() => vi.advanceTimersByTime(1500));
  expect(result.current.alerts.map((a) => a.message)).toEqual(["two"]);
});
