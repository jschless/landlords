// Storage can be unavailable, e.g. when cookies are blocked. Carry on without it.
const memory = new Map();

export function load(key) {
  try {
    return localStorage.getItem(key) ?? memory.get(key) ?? null;
  } catch {
    return memory.get(key) ?? null;
  }
}

export function save(key, value) {
  memory.set(key, value);
  try {
    localStorage.setItem(key, value);
  } catch {
    // Kept in memory for this visit.
  }
}

/** The secret that proves to the server who we are, so we can return to our seat. */
export function playerToken() {
  let token = load("playerToken");
  if (!token) {
    const bytes = crypto.getRandomValues(new Uint8Array(16));
    token = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("");
    save("playerToken", token);
  }
  return token;
}
