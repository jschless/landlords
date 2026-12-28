import { useEffect, useRef, useState } from "react";

const EFFECTS = {
  bomb: { name: "bomb", src: "/effects/bomb.webp" },
  rocket: { name: "rocket", src: "/effects/rocket.jpeg" },
  airplane: { name: "airplane", src: "/effects/airplane.webp" },
  "airplane + singles": { name: "airplane", src: "/effects/airplane.webp" },
  "airplane + pairs": { name: "airplane", src: "/effects/airplane.webp" },
};

/** A short animation when somebody makes a big play. */
export default function Effect({ rounds }) {
  const turns = rounds.flat();
  const seen = useRef(turns.length); // don't replay old turns after reconnecting
  const [effect, setEffect] = useState(null);

  useEffect(() => {
    const isNew = turns.length > seen.current;
    seen.current = turns.length;
    const latest = EFFECTS[turns.at(-1)?.play?.kind];
    if (isNew && latest) setEffect({ ...latest, id: turns.length });
  }, [turns.length]);

  if (!effect) return null;
  return (
    <img
      key={effect.id}
      className={`effect ${effect.name}`}
      src={effect.src}
      alt=""
      onAnimationEnd={() => setEffect(null)}
    />
  );
}
