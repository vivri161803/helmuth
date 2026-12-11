import { useEffect, useRef, useState } from 'react';
import { resolveTileColor, UI_COLORS } from '../board/sprites/palette';
import { drawPawnSprite } from '../board/sprites/pawns';

export const BLOCK_COUNT = 12;
const BLOCK_FILL_STEP_MS = 70;
const PAWN_SIZE = 20;
const WAIT_STEP_MS = 110;

type Phase = { current: number; total: number };

type PixelProgressProps = {
  label: string;
  phase?: Phase;
  percent?: number | null;
};

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || typeof window.matchMedia !== 'function') return false;
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
}

function filledBlocks(phase: Phase | undefined, percent: number | null | undefined): number | null {
  if (phase) return Math.round((Math.min(phase.current, phase.total) * BLOCK_COUNT) / phase.total);
  if (typeof percent === 'number') {
    const clamped = Math.min(Math.max(percent, 0), 100);
    return Math.round((clamped * BLOCK_COUNT) / 100);
  }
  return null;
}

function PawnSprite() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const ctx = canvas?.getContext('2d');
    if (!canvas || !ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    drawPawnSprite(ctx, 'torri', resolveTileColor('inchiostro'), 2, 0, 0);
  }, []);

  return (
    <canvas
      ref={canvasRef}
      width={PAWN_SIZE}
      height={PAWN_SIZE}
      aria-hidden="true"
      style={{ display: 'block', imageRendering: 'pixelated' }}
    />
  );
}

export function PixelProgress({ label, phase, percent }: PixelProgressProps) {
  const [reduced] = useState(prefersReducedMotion);
  const filled = filledBlocks(phase, percent);
  const waiting = filled === null;
  const filledCount = filled ?? 0;
  const [fillTrack, setFillTrack] = useState({ count: filledCount, from: filledCount });
  if (fillTrack.count !== filledCount) {
    setFillTrack({ count: filledCount, from: fillTrack.count });
  }
  const fillFrom = Math.min(fillTrack.from, filledCount);

  const lastFilled = filledCount - 1;
  const showsPercent = !phase && typeof percent === 'number';
  const ariaValue = showsPercent ? Math.min(Math.max(Math.round(percent), 0), 100) : undefined;

  return (
    <div
      className="hm-pixel"
      role="progressbar"
      aria-label={label}
      aria-valuemin={showsPercent ? 0 : undefined}
      aria-valuemax={showsPercent ? 100 : undefined}
      aria-valuenow={ariaValue}
      data-motion={reduced ? 'reduced' : 'full'}
      data-waiting={waiting ? 'true' : 'false'}
    >
      <div className="hm-pixel-caption">
        <span className="hm-pixel-label">{label}</span>
        {phase ? (
          <span className="hm-pixel-count">{`${phase.current}/${phase.total}`}</span>
        ) : null}
        {showsPercent ? <span className="hm-pixel-count">{`${ariaValue}%`}</span> : null}
      </div>
      <div className="hm-pixel-track">
        <div
          data-testid="progress-pawn"
          data-block={String(lastFilled)}
          className="hm-pixel-pawn"
          style={{
            left: `calc(${((Math.max(lastFilled, 0) + 0.5) * 100) / BLOCK_COUNT}% - ${PAWN_SIZE / 2}px)`,
            visibility: lastFilled < 0 && !waiting ? 'hidden' : undefined,
            transition: reduced ? 'none' : `left ${BLOCK_FILL_STEP_MS * 3}ms steps(3, end)`,
            animation: reduced
              ? 'none'
              : waiting
                ? 'hm-pixel-hop 600ms steps(1, end) infinite'
                : undefined,
          }}
        >
          <PawnSprite />
        </div>
        <div className="hm-pixel-blocks">
          {Array.from({ length: BLOCK_COUNT }, (_, index) => {
            const isFilled = index < filledCount;
            const isNew = !reduced && isFilled && index >= fillFrom;
            return (
              <span
                key={index}
                data-testid="progress-block"
                data-filled={isFilled ? 'true' : 'false'}
                className={isFilled ? 'hm-pixel-block hm-pixel-block-filled' : 'hm-pixel-block'}
                style={{
                  background: isFilled ? UI_COLORS.terracotta : undefined,
                  animation: isNew
                    ? `hm-pixel-fill ${BLOCK_FILL_STEP_MS}ms steps(1, end) ${(index - fillFrom) * BLOCK_FILL_STEP_MS}ms both`
                    : waiting && !reduced
                      ? `hm-pixel-wait ${BLOCK_COUNT * WAIT_STEP_MS}ms steps(1, end) ${index * WAIT_STEP_MS}ms infinite`
                      : undefined,
                }}
              />
            );
          })}
        </div>
      </div>
    </div>
  );
}
