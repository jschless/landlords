export default function HowToPlay() {
  return (
    <details className="how-to">
      <summary>How to play</summary>
      <p>
        <strong>Goal.</strong> Get rid of all your cards. The landlord plays
        alone against two peasants, who win together if either goes out first.
      </p>
      <p>
        <strong>Bidding.</strong> Whoever flips a card bids first. Bid up to 3
        to become the landlord, who gets three extra cards and leads.
      </p>
      <p>
        <strong>Playing.</strong> Beat the last play with the same type and
        number of cards, only higher, or pass. After two passes, whoever played
        last leads anything they like.
      </p>
      <p>
        <strong>Order.</strong> 3 is low, then up to K, A, 2, the black joker
        and the red joker.
      </p>
      <ul>
        <li>Single, pair or triple</li>
        <li>Triple with any single or pair</li>
        <li>Straight: five or more in a row, up to the ace</li>
        <li>Pair straight: three or more pairs in a row</li>
        <li>
          Airplane: two or more triples in a row, optionally with a single or a
          pair for each
        </li>
        <li>Four of a kind with two singles or two pairs</li>
        <li>
          Bomb: four of a kind on its own. It beats everything above and doubles
          the stakes.
        </li>
        <li>
          Rocket: both jokers. It beats everything and doubles the stakes.
        </li>
      </ul>
      <p>
        Just select your cards. There&rsquo;s no need to say which are extras.
      </p>
    </details>
  );
}
