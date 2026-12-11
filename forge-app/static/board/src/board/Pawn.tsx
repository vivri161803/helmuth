import type { DragEvent, KeyboardEvent } from 'react';
import type { Decision, DecisionState } from '../api/client';
import type { HexCoord } from './layout';
import { resolveTileColor, UI_COLORS } from './sprites/palette';
import { pawnSpriteCells, ruinSpriteCells, type SpriteCell } from './sprites/pawns';

const STATE_LABELS: Record<DecisionState, string> = {
  confirmed: 'Confirmed',
  challenged: 'Under discussion',
  superseded: 'Superseded',
  abandoned: 'Abandoned',
  new: 'New',
};

export function hasAccent(decision: Decision): boolean {
  if (decision.state === 'confirmed') return false;
  if (decision.state === 'abandoned') return !decision.accepted_at;
  return true;
}

export function isInDrift(decision: Decision): boolean {
  return decision.state !== 'confirmed' && !decision.accepted_at;
}

function SpriteSvg({
  cells,
  background,
}: {
  cells: SpriteCell[];
  background?: string;
}) {
  return (
    <svg
      width="21"
      height="21"
      viewBox="0 0 21 21"
      aria-hidden="true"
      style={{
        display: 'block',
        shapeRendering: 'crispEdges',
        background,
      }}
    >
      {cells.map((cell, index) => (
        <rect
          key={index}
          x={cell.x}
          y={cell.y}
          width="3"
          height="3"
          fill={cell.f}
        />
      ))}
    </svg>
  );
}

export function LegendPawn({ state }: { state: DecisionState }) {
  const isRuin = state === 'abandoned';
  const hasAccentOutline = state === 'superseded' || state === 'new';
  const hasBlink = state === 'challenged' || state === 'new';
  const cells = isRuin
    ? ruinSpriteCells(UI_COLORS.ruinFill, UI_COLORS.ruinOutline)
    : pawnSpriteCells(
        'edifici',
        UI_COLORS.anthracite,
        hasAccentOutline ? UI_COLORS.terracotta : UI_COLORS.tileSurface,
      );

  return (
    <span
      data-testid="legend-pawn"
      style={{
        position: 'relative',
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        width: 21,
        height: 21,
      }}
    >
      <SpriteSvg cells={cells} background="#9cb071" />
      {hasBlink ? (
        <span
          className="sd-pulse"
          style={{
            position: 'absolute',
            right: 0,
            top: 0,
            width: 5,
            height: 5,
            background: UI_COLORS.terracotta,
            boxShadow: `0 0 0 1px ${UI_COLORS.tileSurface}`,
          }}
        />
      ) : null}
    </span>
  );
}

type PawnProps = {
  decision: Decision;
  pawnSet: string;
  tileColor: string;
  hexCoord?: HexCoord;
  slot?: number;
  selected?: boolean;
  proposedTileTitle?: string | null;
  readOnly?: boolean;
  changed?: boolean;
  benchStyle?: boolean;
  onSelect?: (decision: Decision) => void;
};

export function Pawn({
  decision,
  pawnSet,
  tileColor,
  hexCoord,
  slot,
  selected = false,
  proposedTileTitle = null,
  readOnly = false,
  changed = false,
  benchStyle = false,
  onSelect,
}: PawnProps) {
  const accent = hasAccent(decision);
  const provisional = Boolean(decision.open_transition_id);
  const ruin = decision.state === 'abandoned';
  const hasAccentOutline =
    decision.state === 'superseded' ||
    decision.state === 'new' ||
    (decision.state === 'abandoned' && !decision.accepted_at);
  const showBlinkPixel = decision.state === 'challenged' || decision.state === 'new';

  const swatch = resolveTileColor(tileColor);
  const cells = ruin
    ? ruinSpriteCells(
        UI_COLORS.ruinFill,
        hasAccentOutline ? UI_COLORS.terracotta : UI_COLORS.ruinOutline,
      )
    : pawnSpriteCells(
        pawnSet,
        swatch.fill,
        hasAccentOutline ? UI_COLORS.terracotta : swatch.outline,
      );

  const slotValue =
    decision.slot !== null && decision.slot !== undefined
      ? String(decision.slot)
      : slot !== undefined
        ? String(slot)
        : undefined;

  const ariaLabel = `${decision.statement} — ${STATE_LABELS[decision.state]}${provisional ? ', to confirm' : ''}`;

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
      className={changed ? 'hm-pawn sd-pawn sd-pop' : 'hm-pawn sd-pawn'}
      role="button"
      tabIndex={0}
      draggable={!readOnly}
      aria-label={ariaLabel}
      title={decision.statement}
      data-decision-id={decision.id}
      data-tile-id={decision.tile_id ?? undefined}
      data-slot={slotValue}
      data-q={hexCoord ? String(hexCoord[0]) : undefined}
      data-r={hexCoord ? String(hexCoord[1]) : undefined}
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
        minWidth: 28,
        minHeight: 28,
        padding: proposedTileTitle ? '2px 4px' : 0,
        margin: 0,
        border: 0,
        background: benchStyle ? UI_COLORS.tileSurface : 'transparent',
        cursor: readOnly ? 'pointer' : 'grab',
        display: 'inline-flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        opacity: ruin ? 0.75 : 1,
        boxShadow: changed ? `0 0 0 2px ${UI_COLORS.terracotta}` : undefined,
        boxSizing: 'border-box',
      }}
    >
      {selected ? (
        <span
          aria-hidden="true"
          style={{
            position: 'absolute',
            inset: -1,
            border: `2px solid ${UI_COLORS.anthracite}`,
            boxShadow: `0 0 0 2px ${UI_COLORS.tileSurface}`,
            pointerEvents: 'none',
          }}
        />
      ) : null}
      {provisional ? (
        <span
          aria-hidden="true"
          style={{
            position: 'absolute',
            inset: 1,
            border: `2px dashed ${UI_COLORS.terracotta}`,
            pointerEvents: 'none',
          }}
        />
      ) : null}
      <SpriteSvg cells={cells} />
      {showBlinkPixel ? (
        <span
          className="sd-pulse"
          aria-hidden="true"
          style={{
            position: 'absolute',
            right: 1,
            top: 1,
            width: 6,
            height: 6,
            background: UI_COLORS.terracotta,
            boxShadow: `0 0 0 1px ${UI_COLORS.tileSurface}`,
            pointerEvents: 'none',
          }}
        />
      ) : null}
      {proposedTileTitle ? (
        <span
          style={{
            fontSize: 9,
            color: UI_COLORS.anthracite,
            borderTop: `1px dashed ${UI_COLORS.anthracite}`,
            marginTop: 2,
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
  hexCoord?: HexCoord;
  onSelect?: (decision: Decision) => void;
};

export function OriginRuin({
  decision,
  tileId,
  slot,
  hexCoord,
  onSelect,
}: OriginRuinProps) {
  const cells = ruinSpriteCells(UI_COLORS.originRuinFill, UI_COLORS.originRuinOutline);

  return (
    <div
      data-testid="ruin"
      data-decision-id={decision.id}
      data-tile-id={tileId}
      data-slot={String(slot)}
      data-q={hexCoord ? String(hexCoord[0]) : undefined}
      data-r={hexCoord ? String(hexCoord[1]) : undefined}
      title={`Previous location of: ${decision.statement}`}
      onClick={() => onSelect?.(decision)}
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        justifyContent: 'center',
        cursor: 'pointer',
        opacity: 0.85,
      }}
    >
      <SpriteSvg cells={cells} />
    </div>
  );
}
