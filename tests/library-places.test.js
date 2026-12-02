import test from 'node:test';
import assert from 'node:assert/strict';
import { BookPlaces, swarmLimit } from '../static/library-places.js';

const stories = count => Array.from({ length: count }, (_, index) => index);

function checkPlaces(places, total) {
  const occupied = [...places.shelves, ...places.swarm].filter(story => story !== null);
  assert.equal(occupied.length, total);
  assert.equal(new Set(occupied).size, total);
  places.homes.forEach(({ shelf, slot }, story) => {
    assert.equal((shelf ? places.shelves : places.swarm)[slot], story);
  });
}

test('every story starts on a shelf and the opening fills at most a hundred swarm places', () => {
  for (const total of [0, 1, 10, 100, 101, 102, 1004]) {
    const shelfOrder = stories(total).reverse();
    const places = new BookPlaces(shelfOrder);
    assert.deepEqual(places.shelves, shelfOrder);
    assert.equal(places.swarm.length, Math.min(swarmLimit, Math.max(0, total - 1)));
    assert.ok(places.swarm.every(story => story === null));
    checkPlaces(places, total);
    places.swarm.forEach((_, slot) => places.exchange(slot, slot));
    assert.equal(places.shelves.filter(story => story !== null).length, total - places.swarm.length);
    checkPlaces(places, total);
  }
});

test('an exchange gives the swarm and shelf books each other’s places without disturbing desk reservations', () => {
  const places = new BookPlaces(stories(1004));
  places.swarm.forEach((_, slot) => places.exchange(slot, slot));
  const desk = places.homes[100];
  for (let slot = 0; slot < places.swarm.length; slot++) {
    const shelfSlot = 101 + slot;
    const previous = places.swarm[slot];
    const next = places.shelves[shelfSlot];
    places.exchange(shelfSlot, slot);
    assert.deepEqual(places.homes[previous], { shelf: true, slot: shelfSlot });
    assert.deepEqual(places.homes[next], { shelf: false, slot });
    assert.equal(places.homes[100], desk);
    checkPlaces(places, 1004);
  }
});
