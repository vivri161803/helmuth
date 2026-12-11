import {
  CELL_SIZE,
  HEX_DIRS,
  HEX_NORMALS,
  HEX_RADIUS,
  SQ3,
  hexAdd,
  hexAt,
  hexCenter,
  hexKey,
  type HexCoord,
} from '../layout';
import { UI_COLORS } from './palette';

export type BiomeSpec = {
  g: string;
  g2: string;
  d: string;
  frame: string;
};

export type WeatherKind = 'clear' | 'clouds' | 'rain';

export type PixelRect = {
  x: number;
  y: number;
  w: number;
  h: number;
  f: string;
};

type CachedGround = {
  rects: PixelRect[];
  shuffled: [number, number][];
  inside: Record<string, boolean>;
};

export const BIOMES: Record<string, BiomeSpec> = {
  prateria: { g: '#9cb071', g2: '#8fa466', d: '#6e8f55', frame: '#3f5a2c' },
  foresta: { g: '#6e8f55', g2: '#63814c', d: '#3f5f36', frame: '#2e4626' },
  montagna: { g: '#8e8a80', g2: '#7f7b72', d: '#e8e6df', frame: '#4a4740' },
  tundra: { g: '#c9d3d2', g2: '#b9c4c3', d: '#8fa3a8', frame: '#3e5459' },
  deserto: { g: '#d8c08a', g2: '#cdb37c', d: '#b0915a', frame: '#6b5428' },
  lava: { g: '#4a3a36', g2: '#5a4640', d: '#8c3b2e', frame: '#3a2a26' },
  vulcano: { g: '#4a3a36', g2: '#5a4640', d: '#8c3b2e', frame: '#3a2a26' },
  mare: { g: '#4f86a8', g2: '#457a9b', d: '#8db8d0', frame: '#1f4a66' },
  palude: { g: '#6f7a52', g2: '#626c48', d: '#4a5a3a', frame: '#3a4228' },
};

const CLOUD_OFFSETS: readonly [number, number][] = [
  [0, 0],
  [1, 0],
  [2, 0],
  [-1, 1],
  [0, 1],
  [1, 1],
  [2, 1],
  [3, 1],
];

const RAIN_OFFSETS: readonly [number, number][] = [
  [0, 3],
  [0, 4],
  [2, 3],
  [2, 4],
  [1, 5],
];

const GROUND_CACHE = new Map<string, CachedGround>();

function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function hashStr(value: string): number {
  let h = 2166136261;
  for (let i = 0; i < value.length; i += 1) {
    h ^= value.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

export function resolveBiome(name: string): BiomeSpec {
  return BIOMES[name] ?? BIOMES.montagna;
}

export function weatherKind(driftCount: number, totalCount: number): WeatherKind {
  if (totalCount === 0 || driftCount === 0) return 'clear';
  return driftCount / totalCount < 0.4 ? 'clouds' : 'rain';
}

function baseGround(
  tileId: string,
  biomeName: string,
  cells: readonly HexCoord[],
): CachedGround {
  const cacheKey = `${tileId}:${biomeName}:${cells.map(hexKey).join(';')}`;
  const existing = GROUND_CACHE.get(cacheKey);
  if (existing) return existing;

  const biome = resolveBiome(biomeName);
  const cellSet: Record<string, boolean> = {};
  let x0 = Infinity;
  let x1 = -Infinity;
  let y0 = Infinity;
  let y1 = -Infinity;

  for (const cell of cells) {
    cellSet[hexKey(cell)] = true;
    const [cx, cy] = hexCenter(cell);
    x0 = Math.min(x0, cx - HEX_RADIUS);
    x1 = Math.max(x1, cx + HEX_RADIUS);
    y0 = Math.min(y0, cy - HEX_RADIUS);
    y1 = Math.max(y1, cy + HEX_RADIUS);
  }

  const apothem = (HEX_RADIUS * SQ3) / 2;
  const inset = 3.5;
  const rects: PixelRect[] = [];
  const all: [number, number][] = [];
  const inside: Record<string, boolean> = {};

  const i0 = Math.floor(x0 / CELL_SIZE);
  const i1 = Math.ceil(x1 / CELL_SIZE);
  const j0 = Math.floor(y0 / CELL_SIZE);
  const j1 = Math.ceil(y1 / CELL_SIZE);

  for (let j = j0; j <= j1; j += 1) {
    let run: number | null = null;
    for (let i = i0; i <= i1 + 1; i += 1) {
      let inn = false;
      if (i <= i1) {
        const px = i * CELL_SIZE + CELL_SIZE / 2;
        const py = j * CELL_SIZE + CELL_SIZE / 2;
        const c = hexAt(px, py);
        if (cellSet[hexKey(c)]) {
          const [cx, cy] = hexCenter(c);
          inn = true;
          for (let k = 0; k < 6; k += 1) {
            if (cellSet[hexKey(hexAdd(c, HEX_DIRS[k]))]) continue;
            const proj =
              (px - cx) * HEX_NORMALS[k][0] + (py - cy) * HEX_NORMALS[k][1];
            if (apothem - proj < inset) {
              inn = false;
              break;
            }
          }
        }
      }
      if (inn) {
        all.push([i, j]);
        inside[`${i},${j}`] = true;
        if (run === null) run = i;
      } else if (run !== null) {
        rects.push({
          x: run * CELL_SIZE,
          y: j * CELL_SIZE,
          w: (i - run) * CELL_SIZE,
          h: CELL_SIZE,
          f: biome.g,
        });
        run = null;
      }
    }
  }

  const rand = mulberry32(hashStr(`${tileId}:${biomeName}`));
  for (const [i, j] of all) {
    if (rand() < 0.08) {
      rects.push({
        x: i * CELL_SIZE,
        y: j * CELL_SIZE,
        w: CELL_SIZE,
        h: CELL_SIZE,
        f: biome.g2,
      });
    }
  }

  const shuffled = all.slice();
  for (let k = shuffled.length - 1; k > 0; k -= 1) {
    const m = Math.floor(rand() * (k + 1));
    const tmp = shuffled[k];
    shuffled[k] = shuffled[m];
    shuffled[m] = tmp;
  }

  const built: CachedGround = { rects, shuffled, inside };
  GROUND_CACHE.set(cacheKey, built);
  return built;
}

export function tileGroundPixels(
  tileId: string,
  biomeName: string,
  cells: readonly HexCoord[],
  distinctCount: number,
  driftCount: number,
  totalCount: number,
): PixelRect[] {
  const biome = resolveBiome(biomeName);
  const ground = baseGround(tileId, biomeName, cells);
  const pixels = ground.rects.slice();

  const decorCount = Math.min(
    40 * cells.length,
    Math.floor((distinctCount * distinctCount) / 2),
    ground.shuffled.length,
  );
  for (let k = 0; k < decorCount; k += 1) {
    const [i, j] = ground.shuffled[k];
    pixels.push({
      x: i * CELL_SIZE,
      y: j * CELL_SIZE,
      w: CELL_SIZE,
      h: CELL_SIZE,
      f: biome.d,
    });
  }

  const ratio = totalCount > 0 ? driftCount / totalCount : 0;
  if (ratio > 0 && ground.shuffled.length > 0) {
    const cloudCount = Math.max(1, Math.round(ratio * 4 * cells.length));
    const cloudColor = ratio < 0.4 ? UI_COLORS.cloudLight : UI_COLORS.cloudHeavy;
    for (let k = 0; k < cloudCount; k += 1) {
      const [ci, cj] = ground.shuffled[(60 + k * 37) % ground.shuffled.length];
      for (const [dx, dy] of CLOUD_OFFSETS) {
        if (ground.inside[`${ci + dx},${cj + dy}`]) {
          pixels.push({
            x: (ci + dx) * CELL_SIZE,
            y: (cj + dy) * CELL_SIZE,
            w: CELL_SIZE,
            h: CELL_SIZE,
            f: cloudColor,
          });
        }
      }
      if (ratio >= 0.4) {
        for (const [dx, dy] of RAIN_OFFSETS) {
          if (ground.inside[`${ci + dx},${cj + dy}`]) {
            pixels.push({
              x: (ci + dx) * CELL_SIZE + 2,
              y: (cj + dy) * CELL_SIZE,
              w: 2,
              h: CELL_SIZE,
              f: UI_COLORS.rain,
            });
          }
        }
      }
    }
  }

  return pixels;
}
