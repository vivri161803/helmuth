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
        marginTop: 12,
        padding: '10px 14px',
        minHeight: 54,
        background: UI_COLORS.tileSurface,
        border: dragOver
          ? `2px solid ${UI_COLORS.terracotta}`
          : `1px solid ${UI_COLORS.anthracite}`,
        borderRadius: 4,
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
      }}
    >
      <div style={{ fontSize: 12, fontWeight: 600, color: UI_COLORS.anthracite }}>Other</div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        {decisions.length === 0 ? (
          <span style={{ fontSize: 12, color: '#6b675f' }}>
            Drop a decision here to place it outside any tile.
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
                pawnSet="torri"
                tileColor="inchiostro"
                size={24}
                selected={decision.id === selectedDecisionId}
                proposedTileTitle={proposedTile?.title ?? null}
                readOnly={readOnly}
                changed={changedDecisionIds?.has(decision.id) ?? false}
                onSelect={onSelectDecision}
              />
            );
          })
        )}
      </div>
    </section>
  );
}
