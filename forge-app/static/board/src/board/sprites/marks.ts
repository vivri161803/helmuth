import { UI_COLORS } from './palette';
import { drawPawnSprite } from './pawns';

const RUIN_PALETTE = {
  dark: UI_COLORS.ruinDark,
  primary: UI_COLORS.ruinMid,
  light: UI_COLORS.ruinLight,
};

export function drawRuinSprite(
  ctx: CanvasRenderingContext2D,
  pawnSet: string,
  scale: number,
  offsetX: number,
  offsetY: number,
): void {
  drawPawnSprite(ctx, pawnSet, RUIN_PALETTE, scale, offsetX, offsetY);
}

export function drawAccentBorder(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
): void {
  ctx.strokeStyle = UI_COLORS.terracotta;
  ctx.lineWidth = 2;
  ctx.strokeRect(1, 1, width - 2, height - 2);
}

export function drawAccentPixel(
  ctx: CanvasRenderingContext2D,
  width: number,
  visible: boolean,
): void {
  if (!visible) return;
  ctx.fillStyle = UI_COLORS.terracotta;
  ctx.fillRect(width - 5, 2, 3, 3);
}

export function drawProvisionalBox(
  ctx: CanvasRenderingContext2D,
  width: number,
  height: number,
): void {
  ctx.save();
  ctx.strokeStyle = UI_COLORS.anthracite;
  ctx.lineWidth = 1;
  ctx.setLineDash([2, 2]);
  ctx.strokeRect(0.5, 0.5, width - 1, height - 1);
  ctx.restore();
}
