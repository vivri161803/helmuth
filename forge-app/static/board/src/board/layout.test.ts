import { describe, expect, it } from 'vitest';
import { hexesNeeded, layoutTiles } from './layout';
import { makeDecision } from './boardFixture';

type Hex = [number, number];

function dist(a: Hex, b: Hex): number {
  const dq = a[0] - b[0];
  const dr = a[1] - b[1];
  return (Math.abs(dq) + Math.abs(dr) + Math.abs(dq + dr)) / 2;
}

function contiguous(region: Hex[]): boolean {
  const seen = new Set<number>([0]);
  const queue = [0];
  while (queue.length) {
    const i = queue.shift() as number;
    region.forEach((h, j) => {
      if (!seen.has(j) && dist(region[i], h) === 1) {
        seen.add(j);
        queue.push(j);
      }
    });
  }
  return seen.size === region.length;
}

function expectValid(regions: Record<string, Hex[]>, needed: Record<string, number>) {
  const keys = new Set<string>();
  for (const [id, region] of Object.entries(regions)) {
    expect(region.length).toBe(Math.max(1, needed[id]));
    expect(contiguous(region)).toBe(true);
    for (const [q, r] of region) {
      const key = `${q},${r}`;
      expect(keys.has(key)).toBe(false);
      keys.add(key);
    }
  }
}

describe('hexesNeeded', () => {
  it('T24-A1 una tile con slot fino a 4 occupa un esagono', () => {
    const ds = [0, 1, 4].map((s) => makeDecision(`d${s}`, { slot: s }));
    expect(hexesNeeded(ds as never, 't-arch')).toBe(1);
  });

  it('T24-A1 lo slot 5 porta la tile a due esagoni e lo slot 10 a tre', () => {
    const two = [0, 5].map((s) => makeDecision(`d${s}`, { slot: s }));
    const three = [0, 10].map((s) => makeDecision(`d${s}`, { slot: s }));
    expect(hexesNeeded(two as never, 't-arch')).toBe(2);
    expect(hexesNeeded(three as never, 't-arch')).toBe(3);
  });

  it('T24-A1 una tile senza decisioni occupa comunque un esagono', () => {
    expect(hexesNeeded([], 't-arch')).toBe(1);
  });

  it('T24-A1 le rovine d\'origine occupano slot', () => {
    const ds = [
      makeDecision('d1', { tile_id: 't-api', slot: 0 }),
      makeDecision('d2', { tile_id: 't-arch', slot: 1, ruin_tile_id: 't-api', ruin_slot: 7 }),
    ];
    expect(hexesNeeded(ds as never, 't-api')).toBe(2);
  });

  it('T24-A1 senza slot si contano le pedine a gruppi di 5', () => {
    const ds = Array.from({ length: 6 }, (_, i) => makeDecision(`d${i}`, { slot: null }));
    expect(hexesNeeded(ds as never, 't-arch')).toBe(2);
  });

  it('T24-A1 le decisioni di altre tile non contano', () => {
    const ds = [makeDecision('d1', { tile_id: 't-api', slot: 12 })];
    expect(hexesNeeded(ds as never, 't-arch')).toBe(1);
  });
});

describe('layoutTiles', () => {
  it('T24-A1 con un esagono a testa ogni regione e il punto d\'origine', () => {
    const tiles = [
      { id: 'a', q: 0, r: 0 },
      { id: 'b', q: 1, r: -1 },
    ];
    const { regions } = layoutTiles(tiles, { a: 1, b: 1 });
    expect(regions.a).toEqual([[0, 0]]);
    expect(regions.b).toEqual([[1, -1]]);
  });

  it('T24-A1 una tile cresce con esagoni contigui partendo dall\'origine', () => {
    const { regions } = layoutTiles([{ id: 'a', q: 0, r: 0 }], { a: 4 });
    expect(regions.a[0]).toEqual([0, 0]);
    expectValid(regions, { a: 4 });
  });

  it('T24-A2 senza spazio libero le tile vicine si spostano e nulla si sovrappone', () => {
    const ring: Hex[] = [
      [1, 0],
      [1, -1],
      [0, -1],
      [-1, 0],
      [-1, 1],
      [0, 1],
    ];
    const tiles = [
      { id: 'a', q: 0, r: 0 },
      ...ring.map(([q, r], i) => ({ id: `n${i}`, q, r })),
    ];
    const needed: Record<string, number> = { a: 3 };
    ring.forEach((_, i) => {
      needed[`n${i}`] = 1;
    });
    const { regions } = layoutTiles(tiles, needed);
    expectValid(regions, needed);
    expect(regions.a[0]).toEqual([0, 0]);
    const moved = ring.some(([q, r], i) => regions[`n${i}`][0][0] !== q || regions[`n${i}`][0][1] !== r);
    expect(moved).toBe(true);
  });

  it('T24-A2 la funzione non modifica i punti d\'origine ricevuti', () => {
    const tiles = [
      { id: 'a', q: 0, r: 0 },
      { id: 'b', q: 1, r: 0 },
      { id: 'c', q: 0, r: 1 },
    ];
    const copy = JSON.parse(JSON.stringify(tiles));
    layoutTiles(tiles, { a: 5, b: 3, c: 2 });
    expect(tiles).toEqual(copy);
  });

  it('T24-A2 con molte tile che crescono il risultato e valido', () => {
    const tiles = [
      { id: 'a', q: 0, r: 0 },
      { id: 'b', q: 1, r: 0 },
      { id: 'c', q: 0, r: 1 },
      { id: 'd', q: -1, r: 1 },
    ];
    const needed = { a: 6, b: 4, c: 5, d: 1 };
    const { regions } = layoutTiles(tiles, needed);
    expectValid(regions, needed);
  });
});
