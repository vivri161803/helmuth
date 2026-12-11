import { useState, type DragEvent } from 'react';
import type { Decision, Tile } from '../api/client';
import { Pawn } from './Pawn';
import { UI_COLORS } from './sprites/palette';

type BenchProps = {
  decisions: Decision[];
  tilesById: ReadonlyMap<string, Tile>;
  selectedDecisionId?: string | null;
  readOnly?: boolean;
  changedDecisionIds?: ReadonlySet<string>;
  onSelectDecision?: (decision: Decision) => void;
  onDropDecision?: (decisionId: string, tileId: null) => void;
};

export function Bench({
  decisions,
  tilesById,
  selectedDecisionId,
  readOnly = false,
  changedDecisionIds,
  onSelectDecision,
  onDropDecision,
}: BenchProps) {
  const [dragOver, setDragOver] = useState(false);

  const handleDragEnter = (event: DragEvent<HTMLElement>) => {
    if (readOnly) return;
    event.preventDefault();
    setDragOver(true);
  };

  const handleDragOver = (event: DragEvent<HTMLElement>) => {
    if (readOnly) return;
    event.preventDefault();
    if (event.dataTransfer) event.dataTransfer.dropEffect = 'move';
  };

  const handleDragLeave = () => {
    setDragOver(false);
  };

  const handleDrop = (event: DragEvent<HTMLElement>) => {
    if (readOnly) return;
    event.preventDefault();
    setDragOver(false);
    const decisionId = event.dataTransfer.getData('text/plain');
    if (decisionId && onDropDecision) {
      onDropDecision(decisionId, null);
    }
  };

  return (
    <section
      data-testid="bench"
      aria-label="Other"
      onDragEnter={handleDragEnter}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
      onDrop={handleDrop}
      style={{
        marginTop: 6,
        padding: '10px 12px',
        minHeight: 44,
        background: UI_COLORS.ivoryBg,
        border: dragOver
          ? `2px solid ${UI_COLORS.terracotta}`
          : `2px dashed ${UI_COLORS.lineStrong}`,
        display: 'flex',
        alignItems: 'center',
        gap: 12,
        flexWrap: 'wrap',
        boxSizing: 'border-box',
      }}
    >
      <div
        style={{
          fontSize: 11,
          fontWeight: 600,
          letterSpacing: '0.07em',
          textTransform: 'uppercase',
          color: UI_COLORS.label,
        }}
      >
        {`Other · ${decisions.length}`}
      </div>
      {decisions.length === 0 ? (
        <span style={{ fontSize: 12, color: UI_COLORS.muted }}>
          Decisions without a tile. Drag them onto a tile to assign them.
        </span>
      ) : (
        decisions.map((decision) => {
          const proposedTile = decision.pending_tile_id
            ? tilesById.get(decision.pending_tile_id)
            : undefined;
          return (
            <Pawn
              key={decision.id}
              decision={decision}
              pawnSet="edifici"
              tileColor="inchiostro"
              selected={decision.id === selectedDecisionId}
              proposedTileTitle={proposedTile?.title ?? null}
              readOnly={readOnly}
              changed={changedDecisionIds?.has(decision.id) ?? false}
              benchStyle
              onSelect={onSelectDecision}
            />
          );
        })
      )}
    </section>
  );
}
