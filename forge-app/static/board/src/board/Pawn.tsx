import { useEffect, useRef, type DragEvent, type KeyboardEvent } from 'react';
import type { Decision } from '../api/client';
import {
  drawAccentBorder,
  drawAccentPixel,
  drawProvisionalBox,
  drawRuinSprite,
} from './sprites/marks';
import { resolveTileColor, UI_COLORS } from './sprites/palette';
import { drawPawnSprite } from './sprites/pawns';

export function hasAccent(decision: Decision): boolean {
  if (decision.state === 'confirmed') return false;
  if (decision.state === 'abandoned') return !decision.accepted_at;
  return true;
}

export function isInDrift(decision: Decision): boolean {
  return decision.state !== 'confirmed' && !decision.accepted_at;
}

type PawnProps = {
  decision: Decision;
  pawnSet: string;
  tileColor: string;
  size?: number;
  selected?: boolean;
  proposedTileTitle?: string | null;
  readOnly?: boolean;
  changed?: boolean;
  onSelect?: (decision: Decision) => void;
};

export function Pawn({
  decision,
  pawnSet,
  tileColor,
  size = 24,
  selected = false,
  proposedTileTitle = null,
  readOnly = false,
  changed = false,
  onSelect,
}: PawnProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const accent = hasAccent(decision);
  const provisional = Boolean(decision.open_transition_id);
  const ruin = decision.state === 'abandoned';
  const showBorder =
    decision.state === 'superseded' ||
    decision.state === 'new' ||
    (decision.state === 'abandoned' && !decision.accepted_at);
  const showBlinkPixel = decision.state === 'challenged' || decision.state === 'new';

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;

    const draw = (pixelVisible: boolean) => {
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      const scale = Math.max(1, Math.floor((size - 4) / 10));
      const offset = Math.floor((size - scale * 10) / 2);

      if (ruin) {
        drawRuinSprite(ctx, pawnSet, scale, offset, offset);
      } else {
        const swatch = resolveTileColor(tileColor);
        drawPawnSprite(ctx, pawnSet, swatch, scale, offset, offset);
      }

      if (showBorder) {
        drawAccentBorder(ctx, canvas.width, canvas.height);
      }
      if (showBlinkPixel) {
        drawAccentPixel(ctx, canvas.width, pixelVisible);
      }
      if (provisional) {
        drawProvisionalBox(ctx, canvas.width, canvas.height);
      }
    };

    let visible = true;
    draw(visible);
    if (!showBlinkPixel) return;

    const timer = window.setInterval(() => {
      visible = !visible;
      draw(visible);
    }, 600);
    return () => window.clearInterval(timer);
  }, [pawnSet, tileColor, size, ruin, showBorder, showBlinkPixel, provisional]);

  const handleDragStart = (event: DragEvent<HTMLDivElement>) => {
    if (readOnly) {
      event.preventDefault();
      return;
    }
    event.dataTransfer.setData('text/plain', decision.id);
    event.dataTransfer.effectAllowed = 'move';
  };

  const handleKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    if (event.key === 'Enter' || event.key === ' ') {
      event.preventDefault();
      onSelect?.(decision);
    }
  };

  return (
    <div
      data-testid="pawn"
      className="hm-pawn"
      role="button"
      tabIndex={0}
      draggable={!readOnly}
      aria-label={decision.statement}
      title={decision.statement}
      data-decision-id={decision.id}
      data-tile-id={decision.tile_id ?? undefined}
      data-slot={
        decision.slot !== null && decision.slot !== undefined ? String(decision.slot) : undefined
      }
      data-state={decision.state}
      data-accent={accent ? 'true' : 'false'}
      data-provisional={provisional ? 'true' : 'false'}
      data-ruin={ruin ? 'true' : 'false'}
      data-changed={changed ? 'true' : 'false'}
      onDragStart={handleDragStart}
      onClick={() => onSelect?.(decision)}
      onKeyDown={handleKeyDown}
      style={{
        position: 'relative',
        display: 'inline-flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        cursor: readOnly ? 'pointer' : 'grab',
        padding: 1,
        borderRadius: 3,
        border: provisional
          ? `1px dashed ${UI_COLORS.anthracite}`
          : showBorder
            ? `1px solid ${UI_COLORS.terracotta}`
            : selected
              ? `1px solid ${UI_COLORS.anthracite}`
              : '1px solid transparent',
        background: selected ? 'rgba(31, 30, 28, 0.08)' : 'transparent',
        boxShadow: changed ? `0 0 0 2px ${UI_COLORS.terracotta}` : undefined,
        transform: changed ? 'scale(1.12)' : undefined,
        transition: 'transform 200ms ease, box-shadow 200ms ease',
        boxSizing: 'border-box',
      }}
    >
      <canvas
        ref={canvasRef}
        width={size}
        height={size}
        style={{ display: 'block', imageRendering: 'pixelated' }}
      />
      {proposedTileTitle ? (
        <span
          style={{
            fontSize: 9,
            color: UI_COLORS.anthracite,
            borderTop: `1px dashed ${UI_COLORS.anthracite}`,
            paddingTop: 1,
            maxWidth: 72,
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
          }}
        >
          {proposedTileTitle}
        </span>
      ) : null}
    </div>
  );
}

type OriginRuinProps = {
  decision: Decision;
  tileId: string;
  slot: number;
  pawnSet: string;
  size?: number;
  onSelect?: (decision: Decision) => void;
};

export function OriginRuin({
  decision,
  tileId,
  slot,
  pawnSet,
  size = 24,
  onSelect,
}: OriginRuinProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    const scale = Math.max(1, Math.floor((size - 4) / 10));
    const offset = Math.floor((size - scale * 10) / 2);
    drawRuinSprite(ctx, pawnSet, scale, offset, offset);
  }, [pawnSet, size]);

  return (
    <div
      data-testid="ruin"
      data-decision-id={decision.id}
      data-tile-id={tileId}
      data-slot={String(slot)}
      title={`Previous location of: ${decision.statement}`}
      onClick={() => onSelect?.(decision)}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        cursor: 'pointer',
        opacity: 0.8,
      }}
    >
      <canvas
        ref={canvasRef}
        width={size}
        height={size}
        style={{ display: 'block', imageRendering: 'pixelated' }}
      />
    </div>
  );
}
