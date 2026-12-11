import { useMemo, useState, type DragEvent, type PointerEvent } from 'react';
import type { Decision, Tile as TileModel } from '../api/client';
import {
  HEX_RADIUS,
  MAX_PER_HEX,
  PAWN_SPOTS,
  assignTileSlots,
  hexCenter,
  hexKey,
  hexPoints,
  type HexCoord,
} from './layout';
import { isInDrift, OriginRuin, Pawn } from './Pawn';
import { resolveBiome, tileGroundPixels, weatherKind } from './sprites/biomes';
import { UI_COLORS } from './sprites/palette';

export const HEX_SHAPE = 'polygon(25% 0, 75% 0, 100% 50%, 75% 100%, 25% 100%, 0 50%)';

type TileProps = {
  tile: TileModel;
  cells: readonly HexCoord[];
  decisions: Decision[];
  ruins: Decision[];
  selectedDecisionId?: string | null;
  readOnly?: boolean;
  hovered?: boolean;
  changedDecisionIds?: ReadonlySet<string>;
  onHover?: (tileId: string) => void;
  onSelectDecision?: (decision: Decision) => void;
  onDropDecision?: (decisionId: string, tileId: string) => void;
  editing?: boolean;
  dragOffset?: { dx: number; dy: number } | null;
  onTilePointerDown?: (tileId: string, event: PointerEvent<Element>) => void;
  confirmingDelete?: boolean;
  onAskDelete?: (tileId: string) => void;
  onOpenTile?: (tileId: string) => void;
  onConfirmDelete?: (tileId: string) => void;
  onCancelDelete?: () => void;
};

const DELETE_RED = '#9C3C1E';

const MINI_BUTTON = {
  width: 28,
  height: 28,
  padding: 0,
  border: `2px solid ${UI_COLORS.anthracite}`,
  boxShadow: `2px 2px 0 ${UI_COLORS.anthracite}`,
  background: UI_COLORS.tileSurface,
  cursor: 'pointer',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
} as const;

const CROSS_PIXELS: readonly (readonly [number, number])[] = [
  [0, 0], [12, 0], [0, 2], [2, 2], [10, 2], [12, 2], [2, 4], [4, 4], [8, 4], [10, 4],
  [4, 6], [6, 6], [8, 6], [2, 8], [4, 8], [8, 8], [10, 8], [0, 10], [2, 10], [10, 10],
  [12, 10], [0, 12], [12, 12],
];

const GEAR_PIXELS: readonly (readonly [number, number])[] = [
  [6, 0], [8, 0], [10, 0], [2, 2], [6, 2], [8, 2], [10, 2], [14, 2], [4, 4], [6, 4],
  [8, 4], [10, 4], [12, 4], [2, 6], [4, 6], [6, 6], [10, 6], [12, 6], [14, 6], [0, 8],
  [2, 8], [4, 8], [12, 8], [14, 8], [16, 8], [2, 10], [4, 10], [6, 10], [10, 10],
  [12, 10], [14, 10], [4, 12], [6, 12], [8, 12], [10, 12], [12, 12], [2, 14], [6, 14],
  [8, 14], [10, 14], [14, 14], [6, 16], [8, 16], [10, 16],
];

function PixelIcon({ pixels, size }: { pixels: readonly (readonly [number, number])[]; size: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox={`0 0 ${size} ${size}`}
      aria-hidden="true"
      style={{ display: 'block', shapeRendering: 'crispEdges' }}
    >
      {pixels.map(([x, y]) => (
        <rect key={`${x}-${y}`} x={x} y={y} width={2} height={2} fill="currentColor" />
      ))}
    </svg>
  );
}

export function Tile({
  tile,
  cells,
  decisions,
  ruins,
  selectedDecisionId,
  readOnly = false,
  hovered = false,
  changedDecisionIds,
  onHover,
  onSelectDecision,
  onDropDecision,
  editing = false,
  dragOffset = null,
  onTilePointerDown,
  confirmingDelete = false,
  onAskDelete,
  onOpenTile,
  onConfirmDelete,
  onCancelDelete,
}: TileProps) {
  const [dragOver, setDragOver] = useState(false);

  const assignment = useMemo(
    () => assignTileSlots(decisions, ruins),
    [decisions, ruins],
  );
  const capacity = Math.max(cells.length * MAX_PER_HEX, assignment.capacity);
  const driftCount = decisions.filter(isInDrift).length;
  const weather = weatherKind(driftCount, decisions.length);
  const biome = resolveBiome(tile.biome);

  const pixels = useMemo(
    () =>
      tileGroundPixels(
        tile.id,
        tile.biome,
        cells,
        decisions.length + ruins.length,
        driftCount,
        decisions.length,
      ),
    [tile.id, tile.biome, cells, decisions.length, ruins.length, driftCount],
  );

  const bounds = useMemo(() => {
    const centers = cells.map((cell) => hexCenter(cell));
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const [cx, cy] of centers) {
      minX = Math.min(minX, cx - HEX_RADIUS - 6);
      maxX = Math.max(maxX, cx + HEX_RADIUS + 6);
      minY = Math.min(minY, cy - HEX_RADIUS - 6);
      maxY = Math.max(maxY, cy + HEX_RADIUS + 6);
    }
    const byY = centers.slice().sort((a, b) => a[1] - b[1] || a[0] - b[0]);
    const top = byY[0] ?? [0, 0];
    const bottom = byY[byY.length - 1] ?? [0, 0];
    return {
      x: Math.floor(minX),
      y: Math.floor(minY),
      w: Math.ceil(maxX - minX),
      h: Math.ceil(maxY - minY),
      top,
      bottom,
      centers,
    };
  }, [cells]);

  const handleDragEnter = (event: DragEvent<HTMLDivElement>) => {
    if (readOnly) return;
    event.preventDefault();
    setDragOver(true);
    onHover?.(tile.id);
  };

  const handleDragOver = (event: DragEvent<HTMLDivElement>) => {
    if (readOnly) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
  };

  const handleDragLeave = () => {
    setDragOver(false);
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    if (readOnly) return;
    event.preventDefault();
    setDragOver(false);
    const decisionId = event.dataTransfer.getData('text/plain');
    if (decisionId && onDropDecision) {
      onDropDecision(decisionId, tile.id);
    }
  };

  const lifted = !readOnly && (hovered || dragOver || confirmingDelete);
  const stroke = dragOver ? UI_COLORS.anthracite : 'transparent';

  const liftY = lifted ? -6 : 0;
  const dragging = dragOffset !== null;
  const showControls =
    !readOnly && !dragging && !confirmingDelete && (hovered || editing) && Boolean(onAskDelete || onOpenTile);
  const pawnWord = decisions.length === 1 ? 'pawn moves' : 'pawns move';
  const childPointerEvents = dragging ? 'none' : 'auto';
  const centerX = bounds.x + bounds.w / 2;
  const centerY = bounds.y + bounds.h / 2;
  const tileClassName = [
    'hex-tile',
    editing && !dragging ? 'hm-tile-wobble' : '',
    dragging ? 'hm-tile-dragging' : '',
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <div
      className={tileClassName}
      data-tile-id={tile.id}
      data-editing={editing ? 'true' : undefined}
      data-dragging={dragging ? 'true' : undefined}
      data-slot-count={String(capacity)}
      data-q={String(tile.q)}
      data-r={String(tile.r)}
      data-weather={weather}
      title={tile.description}
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      style={{
        position: 'absolute',
        left: 0,
        top: 0,
        width: 0,
        height: 0,
        overflow: 'visible',
        pointerEvents: 'none',
        transformOrigin: `${centerX}px ${centerY}px`,
        translate: dragging ? `${dragOffset.dx}px ${dragOffset.dy}px` : undefined,
        zIndex: confirmingDelete ? 10 : dragging ? 8 : lifted || showControls ? 5 : undefined,
      }}
    >
      <svg
        className="sd-tile"
        width={bounds.w}
        height={bounds.h}
        viewBox={`${bounds.x} ${bounds.y} ${bounds.w} ${bounds.h}`}
        aria-hidden="true"
        style={{
          position: 'absolute',
          left: bounds.x,
          top: bounds.y,
          shapeRendering: 'crispEdges',
          overflow: 'visible',
          pointerEvents: 'none',
          zIndex: lifted ? 2 : 1,
          transform: `translateY(${liftY}px)`,
          filter: lifted ? 'drop-shadow(0 6px 0 rgba(31, 30, 28, 0.25))' : 'none',
        }}
      >
        {pixels.map((rect, index) => (
          <rect
            key={index}
            x={rect.x}
            y={rect.y}
            width={rect.w}
            height={rect.h}
            fill={rect.f}
          />
        ))}
        {cells.map((cell, index) => {
          const [cx, cy] = bounds.centers[index];
          return (
            <polygon
              key={hexKey(cell)}
              data-testid="tile-hex"
              data-tile-id={tile.id}
              data-q={String(cell[0])}
              data-r={String(cell[1])}
              points={hexPoints(cx, cy, HEX_RADIUS - 3)}
              onMouseEnter={() => onHover?.(tile.id)}
              onPointerDown={(event) => onTilePointerDown?.(tile.id, event)}
              style={{
                fill: 'transparent',
                stroke,
                strokeWidth: 3,
                pointerEvents: dragging ? 'none' : 'all',
              }}
            />
          );
        })}
      </svg>

      {assignment.ruinSlots.map(({ decision, slot }) => {
        const hexIndex = Math.min(cells.length - 1, Math.floor(slot / MAX_PER_HEX));
        const coord = cells[hexIndex];
        const [cx, cy] = bounds.centers[hexIndex];
        const [ox, oy] = PAWN_SPOTS[slot % MAX_PER_HEX];
        return (
          <div
            key={`ruin-${decision.id}-${slot}`}
            style={{
              position: 'absolute',
              left: cx + ox,
              top: cy + oy + liftY,
              transform: 'translate(-50%, -50%)',
              transition: 'top 0.18s steps(3, end)',
              pointerEvents: childPointerEvents,
              zIndex: lifted ? 4 : 3,
            }}
          >
            <OriginRuin
              decision={decision}
              tileId={tile.id}
              slot={slot}
              hexCoord={coord}
              onSelect={onSelectDecision}
            />
          </div>
        );
      })}

      {assignment.pawnSlots.map(({ decision, slot }) => {
        const hexIndex = Math.min(cells.length - 1, Math.floor(slot / MAX_PER_HEX));
        const coord = cells[hexIndex];
        const [cx, cy] = bounds.centers[hexIndex];
        const [ox, oy] = PAWN_SPOTS[slot % MAX_PER_HEX];
        return (
          <div
            key={decision.id}
            style={{
              position: 'absolute',
              left: cx + ox,
              top: cy + oy + liftY,
              transform: 'translate(-50%, -50%)',
              transition: 'left 0.5s steps(5, end), top 0.18s steps(3, end)',
              pointerEvents: childPointerEvents,
              zIndex: lifted ? 4 : 3,
            }}
          >
            <Pawn
              decision={decision}
              pawnSet={tile.pawn_set}
              tileColor={tile.color}
              hexCoord={coord}
              slot={slot}
              selected={decision.id === selectedDecisionId}
              readOnly={readOnly}
              changed={changedDecisionIds?.has(decision.id) ?? false}
              onSelect={onSelectDecision}
            />
          </div>
        );
      })}

      <div
        style={{
          position: 'absolute',
          left: bounds.top[0],
          top: bounds.top[1] - HEX_RADIUS * 0.866 + 6 + liftY,
          transform: 'translate(-50%, 0)',
          transition: 'top 0.18s steps(3, end)',
          pointerEvents: 'none',
          zIndex: lifted ? 6 : 5,
        }}
      >
        <button
          className="sd-btn"
          type="button"
          onFocus={() => onHover?.(tile.id)}
          onClick={() => onHover?.(tile.id)}
          aria-label={`${tile.title}: ${decisions.length} decisions, ${driftCount} in drift`}
          style={{
            pointerEvents: childPointerEvents,
            padding: '2px 8px',
            border: `2px solid ${biome.frame}`,
            background: UI_COLORS.tileSurface,
            color: UI_COLORS.anthracite,
            cursor: 'pointer',
            font: 'inherit',
            fontSize: 11,
            fontWeight: 600,
            letterSpacing: '0.05em',
            textTransform: 'uppercase',
            whiteSpace: 'nowrap',
            display: 'inline-flex',
            alignItems: 'center',
            gap: 5,
          }}
        >
          <span>{tile.title}</span>
          <span
            className="hm-mono"
            title={`${driftCount} of ${decisions.length} in drift`}
            style={{
              fontWeight: 500,
              color: driftCount > 0 ? UI_COLORS.terracottaText : UI_COLORS.muted,
            }}
          >
            {`${driftCount}/${decisions.length}`}
          </span>
        </button>
      </div>
      {showControls ? (
        <div
          style={{
            position: 'absolute',
            left: bounds.bottom[0],
            top: bounds.bottom[1] + HEX_RADIUS * 0.866 - 14 + liftY,
            transform: 'translate(-50%, 0)',
            display: 'flex',
            gap: 6,
            pointerEvents: 'auto',
            zIndex: 6,
          }}
        >
          {onAskDelete ? (
            <button
              className="sd-mini"
              type="button"
              aria-label={`Delete the tile ${tile.title}`}
              title="Delete the tile"
              onFocus={() => onHover?.(tile.id)}
              onClick={() => onAskDelete(tile.id)}
              style={{ ...MINI_BUTTON, color: DELETE_RED }}
            >
              <PixelIcon pixels={CROSS_PIXELS} size={14} />
            </button>
          ) : null}
          {onOpenTile ? (
            <button
              className="sd-mini"
              type="button"
              aria-label={`Open the tile panel ${tile.title}`}
              title="Open the tile panel"
              onFocus={() => onHover?.(tile.id)}
              onClick={() => onOpenTile(tile.id)}
              style={{ ...MINI_BUTTON, color: UI_COLORS.anthracite }}
            >
              <PixelIcon pixels={GEAR_PIXELS} size={18} />
            </button>
          ) : null}
        </div>
      ) : null}

      {confirmingDelete && !readOnly ? (
        <div
          role="group"
          aria-label={`Delete the tile ${tile.title}?`}
          style={{
            position: 'absolute',
            left: bounds.bottom[0],
            top: bounds.bottom[1] + HEX_RADIUS * 0.866 - 14 + liftY,
            transform: 'translate(-50%, 0)',
            width: 240,
            padding: '10px 12px',
            background: UI_COLORS.tileSurface,
            border: `2px solid ${UI_COLORS.anthracite}`,
            boxShadow: `3px 3px 0 ${UI_COLORS.anthracite}`,
            fontSize: 12,
            color: UI_COLORS.anthracite,
            pointerEvents: 'auto',
            zIndex: 9,
          }}
        >
          <div>{`Delete «${tile.title}»? Its ${decisions.length} ${pawnWord} to Other and then get reclassified.`}</div>
          <div style={{ display: 'flex', gap: 6, marginTop: 8 }}>
            <button
              className="sd-btn"
              type="button"
              onClick={() => onConfirmDelete?.(tile.id)}
              style={{
                minHeight: 32,
                padding: '0 10px',
                border: `2px solid ${DELETE_RED}`,
                background: DELETE_RED,
                color: '#FFFFFF',
                cursor: 'pointer',
                font: 'inherit',
                fontSize: 12,
                fontWeight: 600,
              }}
            >
              Delete
            </button>
            <button
              className="sd-btn"
              type="button"
              onClick={() => onCancelDelete?.()}
              style={{
                minHeight: 32,
                padding: '0 10px',
                border: '2px solid #CFC9BD',
                background: UI_COLORS.tileSurface,
                color: UI_COLORS.anthracite,
                cursor: 'pointer',
                font: 'inherit',
                fontSize: 12,
              }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
