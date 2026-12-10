import { useEffect, useRef, useState, type DragEvent } from 'react';
import type { Decision, Tile as TileModel } from '../api/client';
import { isInDrift, OriginRuin, Pawn } from './Pawn';
import { drawBiome } from './sprites/biomes';
import { resolveTileColor, UI_COLORS } from './sprites/palette';

const SLOTS_PER_RING = 5;
const HEX_SHAPE = 'polygon(50% 0, 100% 25%, 100% 75%, 50% 100%, 0 75%, 0 25%)';

export function slotCapacity(occupiedSlots: Iterable<number>): number {
  let highest = 0;
  for (const slot of occupiedSlots) {
    if (slot > highest) highest = slot;
  }
  return (Math.floor(highest / SLOTS_PER_RING) + 1) * SLOTS_PER_RING;
}

type TileProps = {
  tile: TileModel;
  decisions: Decision[];
  ruins: Decision[];
  left: number;
  top: number;
  width: number;
  height: number;
  selectedDecisionId?: string | null;
  readOnly?: boolean;
  changedDecisionIds?: ReadonlySet<string>;
  onSelectDecision?: (decision: Decision) => void;
  onDropDecision?: (decisionId: string, tileId: string) => void;
};

export function Tile({
  tile,
  decisions,
  ruins,
  left,
  top,
  width,
  height,
  selectedDecisionId,
  readOnly = false,
  changedDecisionIds,
  onSelectDecision,
  onDropDecision,
}: TileProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const [dragOver, setDragOver] = useState(false);

  const occupied: number[] = [];
  const pawnBySlot = new Map<number, Decision>();
  const unslotted: Decision[] = [];
  for (const decision of decisions) {
    if (decision.slot !== null && decision.slot !== undefined) {
      occupied.push(decision.slot);
      pawnBySlot.set(decision.slot, decision);
    } else {
      unslotted.push(decision);
    }
  }
  const ruinBySlot = new Map<number, Decision>();
  for (const decision of ruins) {
    if (decision.ruin_slot !== null && decision.ruin_slot !== undefined) {
      occupied.push(decision.ruin_slot);
      ruinBySlot.set(decision.ruin_slot, decision);
    }
  }

  let nextFallbackSlot = 0;
  for (const decision of unslotted) {
    while (pawnBySlot.has(nextFallbackSlot) || ruinBySlot.has(nextFallbackSlot)) {
      nextFallbackSlot += 1;
    }
    occupied.push(nextFallbackSlot);
    pawnBySlot.set(nextFallbackSlot, decision);
    nextFallbackSlot += 1;
  }

  const capacity = slotCapacity(occupied);
  const driftCount = decisions.filter(isInDrift).length;
  const swatch = resolveTileColor(tile.color);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    drawBiome(canvas, tile.biome, tile.color, decisions.length, driftCount);
  }, [tile.biome, tile.color, decisions.length, driftCount]);

  const handleDragEnter = (event: DragEvent<HTMLDivElement>) => {
    if (readOnly) return;
    event.preventDefault();
    setDragOver(true);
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

  const columns = capacity <= 5 ? 3 : 5;
  const pawnSize = capacity <= 5 ? 22 : capacity <= 10 ? 16 : 14;
  const slotIndexes = Array.from({ length: capacity }, (_, index) => index);

  return (
    <div
      className="hex-tile"
      data-tile-id={tile.id}
      data-slot-count={String(capacity)}
      data-q={tile.q}
      data-r={tile.r}
      title={tile.description}
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      style={{
        position: 'absolute',
        left,
        top,
        width,
        height,
        clipPath: HEX_SHAPE,
        background: swatch.surface,
        border: dragOver ? `2px solid ${UI_COLORS.terracotta}` : `1px solid ${UI_COLORS.anthracite}`,
        display: 'flex',
        flexDirection: 'column',
        alignItems: 'center',
        justifyContent: 'center',
        textAlign: 'center',
        padding: '22px 10px 18px',
        boxSizing: 'border-box',
        overflow: 'hidden',
      }}
    >
      <canvas
        ref={canvasRef}
        width={Math.round(width)}
        height={Math.round(height)}
        aria-hidden="true"
        style={{
          position: 'absolute',
          inset: 0,
          width: '100%',
          height: '100%',
          pointerEvents: 'none',
          imageRendering: 'pixelated',
        }}
      />
      <span
        style={{
          position: 'relative',
          zIndex: 1,
          fontSize: 11,
          fontWeight: 600,
          color: swatch.dark,
          lineHeight: 1.15,
          marginBottom: 4,
          background: 'rgba(250, 246, 236, 0.78)',
          padding: '1px 4px',
          borderRadius: 2,
        }}
      >
        {tile.title}
      </span>
      <div
        style={{
          position: 'relative',
          zIndex: 1,
          display: 'grid',
          gridTemplateColumns: `repeat(${columns}, ${pawnSize + 4}px)`,
          gap: 2,
          justifyContent: 'center',
          alignItems: 'center',
        }}
      >
        {slotIndexes.map((slotIndex) => {
          const pawnDecision = pawnBySlot.get(slotIndex);
          const ruinDecision = ruinBySlot.get(slotIndex);
          return (
            <div
              key={slotIndex}
              style={{
                width: pawnSize + 4,
                height: pawnSize + 4,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
              }}
            >
              {pawnDecision ? (
                <Pawn
                  decision={pawnDecision}
                  pawnSet={tile.pawn_set}
                  tileColor={tile.color}
                  size={pawnSize}
                  selected={pawnDecision.id === selectedDecisionId}
                  readOnly={readOnly}
                  changed={changedDecisionIds?.has(pawnDecision.id) ?? false}
                  onSelect={onSelectDecision}
                />
              ) : ruinDecision ? (
                <OriginRuin
                  decision={ruinDecision}
                  tileId={tile.id}
                  slot={slotIndex}
                  pawnSet={tile.pawn_set}
                  size={pawnSize}
                  onSelect={onSelectDecision}
                />
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
}
