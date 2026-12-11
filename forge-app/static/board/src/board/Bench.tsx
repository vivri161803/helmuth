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
          ? `1.5px solid ${UI_COLORS.terracotta}`
          : `1px dashed ${UI_COLORS.hexStroke}`,
        borderRadius: 8,
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline', gap: 8 }}>
        <span className="hm-eyebrow" style={{ color: UI_COLORS.label }}>
          Other
        </span>
        <span className="hm-mono" style={{ fontSize: 11, color: UI_COLORS.muted }}>
          {decisions.length}
        </span>
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, alignItems: 'center' }}>
        {decisions.length === 0 ? (
          <span style={{ fontSize: 12, color: UI_COLORS.muted }}>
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
