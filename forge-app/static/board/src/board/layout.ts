import type { Decision } from '../api/client';

export type HexCoord = [number, number];

export type TileOrigin = {
  id: string;
  q: number;
  r: number;
};

export type LayoutResult = {
  regions: Record<string, HexCoord[]>;
  owner: Record<string, string>;
};

export type SlottedDecision = {
  decision: Decision;
  slot: number;
};

export type TileSlotAssignment = {
  pawnSlots: SlottedDecision[];
  ruinSlots: SlottedDecision[];
  capacity: number;
};

export const MAX_PER_HEX = 5;
export const HEX_RADIUS = 84;
export const CELL_SIZE = 6;
export const SQ3 = Math.sqrt(3);

export const HEX_DIRS: readonly HexCoord[] = [
  [1, 0],
  [1, -1],
  [0, -1],
  [-1, 0],
  [-1, 1],
  [0, 1],
];

export const HEX_NORMALS: readonly [number, number][] = HEX_DIRS.map(([dq, dr]) => {
  const x = 1.5 * dq;
  const y = SQ3 * (dr + dq / 2);
  const len = Math.hypot(x, y);
  return [x / len, y / len];
});

export const PAWN_SPOTS: readonly [number, number][] = [
  [-26, -30],
  [26, -30],
  [0, 0],
  [-26, 30],
  [26, 30],
];

export function hexKey(coord: HexCoord): string {
  return `${coord[0]},${coord[1]}`;
}

export function hexAdd(a: HexCoord, b: HexCoord): HexCoord {
  return [a[0] + b[0], a[1] + b[1]];
}

export function hexCenter(coord: HexCoord): [number, number] {
  return [1.5 * HEX_RADIUS * coord[0], SQ3 * HEX_RADIUS * (coord[1] + coord[0] / 2)];
}

export function hexAt(px: number, py: number): HexCoord {
  const x = px / HEX_RADIUS;
  const y = py / HEX_RADIUS;
  const fq = (2 / 3) * x;
  const fr = (-1 / 3) * x + (SQ3 / 3) * y;
  const fs = -fq - fr;
  let q = Math.round(fq);
  let r = Math.round(fr);
  const s = Math.round(fs);
  const dq = Math.abs(q - fq);
  const dr = Math.abs(r - fr);
  const ds = Math.abs(s - fs);
  if (dq > dr && dq > ds) q = -r - s;
  else if (dr > ds) r = -q - s;
  return [q, r];
}

export function hexPoints(cx: number, cy: number, radius: number): string {
  return [0, 60, 120, 180, 240, 300]
    .map((deg) => {
      const rad = (deg * Math.PI) / 180;
      return `${(cx + radius * Math.cos(rad)).toFixed(1)},${(cy + radius * Math.sin(rad)).toFixed(1)}`;
    })
    .join(' ');
}

export function assignTileSlots(
  decisions: readonly Decision[],
  ruins: readonly Decision[],
): TileSlotAssignment {
  const used = new Set<number>();
  const pawnSlots: SlottedDecision[] = [];
  const ruinSlots: SlottedDecision[] = [];
  const unslotted: Decision[] = [];

  for (const decision of decisions) {
    if (decision.slot !== null && decision.slot !== undefined) {
      used.add(decision.slot);
      pawnSlots.push({ decision, slot: decision.slot });
    } else {
      unslotted.push(decision);
    }
  }

  for (const decision of ruins) {
    if (decision.ruin_slot !== null && decision.ruin_slot !== undefined) {
      used.add(decision.ruin_slot);
      ruinSlots.push({ decision, slot: decision.ruin_slot });
    }
  }

  let fallback = 0;
  for (const decision of unslotted) {
    while (used.has(fallback)) fallback += 1;
    used.add(fallback);
    pawnSlots.push({ decision, slot: fallback });
    fallback += 1;
  }

  let highest = 0;
  for (const slot of used) {
    if (slot > highest) highest = slot;
  }
  const capacity = (Math.floor(highest / MAX_PER_HEX) + 1) * MAX_PER_HEX;

  return { pawnSlots, ruinSlots, capacity };
}

export function hexesNeeded(decisions: readonly Decision[], tileId: string): number {
  const tileDecisions: Decision[] = [];
  const tileRuins: Decision[] = [];

  for (const decision of decisions) {
    if (decision.dismissed_at) continue;
    if (decision.tile_id === tileId) tileDecisions.push(decision);
    if (
      decision.ruin_tile_id === tileId &&
      decision.ruin_slot !== null &&
      decision.ruin_slot !== undefined
    ) {
      tileRuins.push(decision);
    }
  }

  const { capacity } = assignTileSlots(tileDecisions, tileRuins);
  return Math.max(1, capacity / MAX_PER_HEX);
}

export function layoutTiles(
  tiles: readonly TileOrigin[],
  needed: Record<string, number>,
): LayoutResult {
  const regions: Record<string, HexCoord[]> = {};
  const owner: Record<string, string> = {};

  for (const tile of tiles) {
    const start: HexCoord = [tile.q, tile.r];
    regions[tile.id] = [start];
    owner[hexKey(start)] = tile.id;
  }

  const compact = (id: string, coord: HexCoord): number =>
    HEX_DIRS.filter((dir) => owner[hexKey(hexAdd(coord, dir))] === id).length;

  for (const tile of tiles) {
    const id = tile.id;
    const target = Math.max(1, needed[id] ?? 1);
    const maxSteps = Math.max(40, target * 2 + 20);
    let guard = 0;

    while (regions[id].length < target && guard < maxSteps) {
      guard += 1;
      const cells = regions[id];
      let gx = 0;
      let gy = 0;
      for (const cell of cells) {
        const [cx, cy] = hexCenter(cell);
        gx += cx / cells.length;
        gy += cy / cells.length;
      }

      let bestFree: { cell: HexCoord; score: number } | null = null;
      for (const cell of cells) {
        for (const dir of HEX_DIRS) {
          const next = hexAdd(cell, dir);
          if (owner[hexKey(next)]) continue;
          const [px, py] = hexCenter(next);
          const score = compact(id, next) * 1000 - Math.hypot(px - gx, py - gy);
          if (!bestFree || score > bestFree.score) {
            bestFree = { cell: next, score };
          }
        }
      }

      if (bestFree) {
        cells.push(bestFree.cell);
        owner[hexKey(bestFree.cell)] = id;
        continue;
      }

      let bestPush: { cell: HexCoord; dir: HexCoord; chain: string[]; score: number } | null = null;
      for (const cell of cells) {
        for (let dirIndex = 0; dirIndex < HEX_DIRS.length; dirIndex += 1) {
          const dir = HEX_DIRS[dirIndex];
          const next = hexAdd(cell, dir);
          const hit = owner[hexKey(next)];
          if (!hit || hit === id) continue;

          const chain: string[] = [];
          const seen = new Set<string>();
          const queue: string[] = [hit];
          let ok = true;
          let moved = 0;

          while (queue.length > 0) {
            const current = queue.shift() as string;
            if (seen.has(current)) continue;
            if (current === id) {
              ok = false;
              break;
            }
            seen.add(current);
            chain.push(current);
            moved += regions[current].length;
            for (const rc of regions[current]) {
              const other = owner[hexKey(hexAdd(rc, dir))];
              if (other && other !== current && !seen.has(other)) {
                queue.push(other);
              }
            }
          }

          if (!ok) continue;
          const [pnx, pny] = hexCenter(next);
          const outward = pnx * HEX_NORMALS[dirIndex][0] + pny * HEX_NORMALS[dirIndex][1];
          const score = -moved * 100000 + compact(id, next) * 1000 + outward / 100;
          if (!bestPush || score > bestPush.score) {
            bestPush = { cell: next, dir, chain, score };
          }
        }
      }

      if (!bestPush) break;

      const pushDir = bestPush.dir;
      for (const pushedId of bestPush.chain) {
        for (const rc of regions[pushedId]) {
          if (owner[hexKey(rc)] === pushedId) {
            delete owner[hexKey(rc)];
          }
        }
      }
      for (const pushedId of bestPush.chain) {
        regions[pushedId] = regions[pushedId].map((rc) => hexAdd(rc, pushDir));
        for (const rc of regions[pushedId]) {
          owner[hexKey(rc)] = pushedId;
        }
      }

      cells.push(bestPush.cell);
      owner[hexKey(bestPush.cell)] = id;
    }
  }

  return { regions, owner };
}

export function freeNeighbors(
  regions: Record<string, HexCoord[]>,
  owner: Record<string, string>,
): HexCoord[] {
  const seen = new Set<string>();
  const result: HexCoord[] = [];
  for (const cells of Object.values(regions)) {
    for (const cell of cells) {
      for (const dir of HEX_DIRS) {
        const next = hexAdd(cell, dir);
        const key = hexKey(next);
        if (owner[key] || seen.has(key)) continue;
        seen.add(key);
        result.push(next);
      }
    }
  }
  return result;
}
