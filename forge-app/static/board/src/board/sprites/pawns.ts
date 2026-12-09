export type SpritePalette = {
  dark: string;
  primary: string;
  light: string;
};

export const PAWN_SPRITES: Record<string, readonly string[]> = {
  torri: [
    '.1.11.1...',
    '.111111...',
    '..1221....',
    '..1231....',
    '..1221....',
    '..1231....',
    '.112211...',
    '.122221...',
    '11111111..',
    '..........',
  ],
  edifici: [
    '...11.....',
    '..1221....',
    '.123321...',
    '11222211..',
    '.123231...',
    '.122221...',
    '.121121...',
    '.121121...',
    '11111111..',
    '..........',
  ],
  barche: [
    '....1.....',
    '...131....',
    '..1331....',
    '.13331....',
    '....1.....',
    '11111111..',
    '.122221...',
    '..1111....',
    '..........',
    '..........',
  ],
  cristalli: [
    '...11.....',
    '..1331....',
    '.132231...',
    '.123321...',
    '12233221..',
    '.122221...',
    '..1221....',
    '...11.....',
    '..........',
    '..........',
  ],
  alberi: [
    '...11.....',
    '..1331....',
    '.132231...',
    '12232221..',
    '.122221...',
    '..1221....',
    '...11.....',
    '...11.....',
    '..1111....',
    '..........',
  ],
};

export function drawPawnSprite(
  ctx: CanvasRenderingContext2D,
  pawnSet: string,
  palette: SpritePalette,
  scale: number,
  offsetX: number,
  offsetY: number,
): void {
  const matrix = PAWN_SPRITES[pawnSet] ?? PAWN_SPRITES.torri;
  for (let row = 0; row < matrix.length; row += 1) {
    const line = matrix[row];
    for (let col = 0; col < line.length; col += 1) {
      const cell = line[col];
      if (cell === '1') ctx.fillStyle = palette.dark;
      else if (cell === '2') ctx.fillStyle = palette.primary;
      else if (cell === '3') ctx.fillStyle = palette.light;
      else continue;
      ctx.fillRect(offsetX + col * scale, offsetY + row * scale, scale, scale);
    }
  }
}
