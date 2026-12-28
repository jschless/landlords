const NAMES = {
  11: "jack",
  12: "queen",
  13: "king",
  14: "ace",
  15: "2",
  16: "black joker",
  17: "red joker",
};

export const cardName = (card) => NAMES[card] ?? String(card);

/**
 * Give each card an id that stays the same as other cards are played, and put the
 * highest cards first.
 */
export function withIds(hand) {
  const seen = {};
  return hand
    .map((card) => {
      seen[card] = (seen[card] ?? 0) + 1;
      return { card, id: `${card}-${seen[card]}` };
    })
    .reverse();
}

/** The ids of cards in the hand that make up the given cards. */
export function idsFor(cards) {
  return new Set(withIds([...cards].sort((a, b) => a - b)).map(({ id }) => id));
}

export function describePlay(play) {
  return play.length > 1 ? `${play.kind} of ${play.length}` : play.kind;
}
