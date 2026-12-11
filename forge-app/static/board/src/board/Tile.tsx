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
};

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
    return {
      x: Math.floor(minX),
      y: Math.floor(minY),
      w: Math.ceil(maxX - minX),
      h: Math.ceil(maxY - minY),
      top,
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

  const lifted = !readOnly && (hovered || dragOver);
  const stroke = dragOver ? UI_COLORS.anthracite : 'transparent';

  const liftY = lifted ? -6 : 0;
  const dragging = dragOffset !== null;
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
        zIndex: dragging ? 8 : undefined,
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
    </div>
  );
}
