export type SpritePalette = {
  dark: string;
  primary: string;
  light: string;
  fill?: string;
  outline?: string;
};

export type SpriteCell = {
  x: number;
  y: number;
  f: string;
};

export const PAWN_SPRITES: Record<string, readonly string[]> = {
  edifici: ['..1..', '.111.', '11111', '11.11', '11.11'],
  alberi: ['..1..', '.111.', '11111', '..1..', '..1..'],
  cristalli: ['..1..', '.111.', '11111', '.111.', '..1..'],
  barche: ['..1..', '..11.', '..1..', '11111', '.111.'],
  torri: ['1.1.1', '11111', '.111.', '.111.', '.111.'],
};

export const RUIN_SPRITE: readonly string[] = [
  '1...1',
  '.1.1.',
  '..1..',
  '.1.1.',
  '1...1',
];

export function spriteCells(
  pattern: readonly string[],
  fill: string,
  outline: string,
): SpriteCell[] {
  const on = (x: number, y: number): boolean =>
    y >= 0 && y < 5 && x >= 0 && x < 5 && pattern[y][x] === '1';
  const out: SpriteCell[] = [];
  for (let y = -1; y <= 5; y += 1) {
    for (let x = -1; x <= 5; x += 1) {
      const f = on(x, y)
        ? fill
        : on(x - 1, y) || on(x + 1, y) || on(x, y - 1) || on(x, y + 1)
          ? outline
          : null;
      if (f) out.push({ x: (x + 1) * 3, y: (y + 1) * 3, f });
    }
  }
  return out;
}

export function pawnSpriteCells(
  pawnSet: string,
  fill: string,
  outline: string,
): SpriteCell[] {
  const pattern = PAWN_SPRITES[pawnSet] ?? PAWN_SPRITES.edifici;
  return spriteCells(pattern, fill, outline);
}

export function ruinSpriteCells(fill: string, outline: string): SpriteCell[] {
  return spriteCells(RUIN_SPRITE, fill, outline);
}

export function drawPawnSprite(
  ctx: CanvasRenderingContext2D,
  pawnSet: string,
  palette: SpritePalette,
  scale: number,
  offsetX: number,
  offsetY: number,
): void {
  const fill = palette.fill ?? palette.primary;
  const outline = palette.outline ?? palette.light;
  const cells = pawnSpriteCells(pawnSet, fill, outline);
  const pad = Math.max(0, Math.floor((10 * scale - 7 * scale) / 2));
  for (const cell of cells) {
    ctx.fillStyle = cell.f;
    ctx.fillRect(
      offsetX + pad + (cell.x / 3) * scale,
      offsetY + pad + (cell.y / 3) * scale,
      scale,
      scale,
    );
  }
}
