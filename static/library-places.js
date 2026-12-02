export const swarmLimit = 100;

export function shuffled(items, random) {
  const result = [...items];
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  return result;
}

// A flying book or a book on the desk keeps its place reserved until it lands.
// Each story has exactly one shelf or swarm slot, even during an exchange.
export class BookPlaces {
  constructor(shelfOrder) {
    this.shelves = [...shelfOrder];
    this.swarm = Array(Math.min(swarmLimit, Math.max(0, shelfOrder.length - 1))).fill(null);
    this.homes = new Array(shelfOrder.length);
    shelfOrder.forEach((storyIndex, slot) => { this.homes[storyIndex] = { shelf: true, slot }; });
  }

  exchange(shelfSlot, swarmSlot) {
    const shelved = this.shelves[shelfSlot];
    const flying = this.swarm[swarmSlot];
    this.shelves[shelfSlot] = flying;
    this.swarm[swarmSlot] = shelved;
    if (shelved !== null) this.homes[shelved] = { shelf: false, slot: swarmSlot };
    if (flying !== null) this.homes[flying] = { shelf: true, slot: shelfSlot };
  }
}
