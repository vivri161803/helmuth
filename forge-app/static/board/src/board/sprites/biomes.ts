import { resolveTileColor, UI_COLORS } from './palette';

type BiomePattern = {
  base: string;
  mid: string;
  detail: string;
  grid: readonly string[];
};

export const BIOMES: Record<string, BiomePattern> = {
  montagna: {
    base: '#ece8df',
    mid: '#d4cfc4',
    detail: '#a8a296',
    grid: [
      '........',
      '...2....',
      '..232...',
      '.23322..',
      '2332232.',
      '22222222',
      '11111111',
      '11111111',
    ],
  },
  prateria: {
    base: '#edf2e4',
    mid: '#d7e3c5',
    detail: '#b5ca9a',
    grid: [
      '........',
      '........',
      '..2...2.',
      '.232.232',
      '11211121',
      '11111111',
      '12111121',
      '11111111',
    ],
  },
  mare: {
    base: '#e5eef4',
    mid: '#c8dce8',
    detail: '#9ebdd1',
    grid: [
      '........',
      '.22..22.',
      '11111111',
      '11331111',
      '11111122',
      '22111111',
      '11113311',
      '11111111',
    ],
  },
  tundra: {
    base: '#eef1f5',
    mid: '#d8dfe8',
    detail: '#b6c3d4',
    grid: [
      '..3..3..',
      '........',
      '.222....',
      '11112221',
      '11111111',
      '12211131',
      '11111111',
      '11111111',
    ],
  },
  palude: {
    base: '#e6ece4',
    mid: '#cad6c5',
    detail: '#9db097',
    grid: [
      '........',
      '....2...',
      '.22232..',
      '11211111',
      '11112221',
      '13311111',
      '11111331',
      '11111111',
    ],
  },
  foresta: {
    base: '#e5efe7',
    mid: '#c6dbc9',
    detail: '#94b89a',
    grid: [
      '..3..3..',
      '.333333.',
      '.232232.',
      '..2..2..',
      '11111111',
      '12111211',
      '11111111',
      '11111111',
    ],
  },
  deserto: {
    base: '#f5efe0',
    mid: '#e6d8b8',
    detail: '#cbb589',
    grid: [
      '........',
      '........',
      '..222...',
      '.23332..',
      '23333222',
      '11111111',
      '11211111',
      '11111121',
    ],
  },
  vulcano: {
    base: '#efe8e4',
    mid: '#d6c8c0',
    detail: '#b49587',
    grid: [
      '...33...',
      '..2222..',
      '.223322.',
      '22222222',
      '11222211',
      '11111111',
      '11121111',
      '11111111',
    ],
  },
};

export function drawBiome(
  canvas: HTMLCanvasElement,
  biomeName: string,
  colorName: string,
  decisionCount: number,
  driftCount: number,
): void {
  const ctx = canvas.getContext('2d');
  if (!ctx) return;

  const width = canvas.width;
  const height = canvas.height;
  const biome = BIOMES[biomeName] ?? BIOMES.montagna;
  const swatch = resolveTileColor(colorName);

  ctx.clearRect(0, 0, width, height);
  ctx.fillStyle = swatch.surface;
  ctx.fillRect(0, 0, width, height);

  const cols = 8;
  const rows = 8;
  const cellW = Math.ceil(width / cols);
  const cellH = Math.ceil(height / rows);

  for (let row = 0; row < rows; row += 1) {
    const line = biome.grid[row] ?? '';
    for (let col = 0; col < cols; col += 1) {
      const ch = line[col];
      if (ch === '1') ctx.fillStyle = biome.base;
      else if (ch === '2') ctx.fillStyle = biome.mid;
      else if (ch === '3') ctx.fillStyle = biome.detail;
      else continue;
      ctx.fillRect(col * cellW, row * cellH, cellW, cellH);
    }
  }

  const landmarks = Math.min(decisionCount, 6);
  ctx.fillStyle = swatch.light;
  ctx.globalAlpha = 0.22;
  for (let i = 0; i < landmarks; i += 1) {
    const x = 14 + ((i * 19) % Math.max(width - 28, 16));
    const y = height - 20 - (i % 2) * 6;
    ctx.fillRect(x, y, 4, 4);
  }
  ctx.globalAlpha = 1;

  if (driftCount >= 1) {
    ctx.fillStyle = UI_COLORS.ruinMid;
    ctx.globalAlpha = 0.35;
    ctx.fillRect(18, 8, 22, 6);
    ctx.fillRect(22, 4, 14, 4);
    if (driftCount >= 2) {
      ctx.fillRect(width - 44, 10, 20, 6);
      ctx.fillRect(width - 40, 6, 12, 4);
    }
    ctx.globalAlpha = 1;
  }

  if (driftCount >= 3) {
    ctx.fillStyle = UI_COLORS.terracotta;
    ctx.globalAlpha = 0.4;
    for (let drop = 0; drop < 5; drop += 1) {
      ctx.fillRect(20 + drop * 16, 18 + (drop % 2) * 6, 2, 6);
    }
    ctx.globalAlpha = 1;
  }
}
