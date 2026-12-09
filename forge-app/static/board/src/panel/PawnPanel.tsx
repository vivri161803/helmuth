import { useEffect, useState, type ChangeEvent } from 'react';
import {
  ApiError,
  getDecisionHistory,
  type Decision,
  type DecisionHistoryResponse,
  type Tile,
} from '../api/client';
import { resolveTileColor, UI_COLORS } from '../board/sprites/palette';

type PawnPanelProps = {
  decision: Decision;
  tiles: Tile[];
  refreshVersion: number;
  moving?: boolean;
  onMove: (decisionId: string, tileId: string | null) => Promise<void> | void;
  onClose: () => void;
};

type HistoryResult =
  | { key: string; kind: 'ready'; data: DecisionHistoryResponse }
  | { key: string; kind: 'error'; message: string };

type HistoryState =
  | { kind: 'loading' }
  | { kind: 'ready'; data: DecisionHistoryResponse }
  | { kind: 'error'; message: string };

const STATE_LABELS: Record<Decision['state'], string> = {
  confirmed: 'Confirmed',
  challenged: 'Challenged',
  superseded: 'Superseded',
  abandoned: 'Abandoned',
  new: 'New',
};

function formatDate(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toISOString().slice(0, 10);
}

function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Could not load decision history.';
}

export function PawnPanel({
  decision,
  tiles,
  refreshVersion,
  moving = false,
  onMove,
  onClose,
}: PawnPanelProps) {
  const requestKey = `${decision.id}:${refreshVersion}`;
  const [result, setResult] = useState<HistoryResult | null>(null);

  useEffect(() => {
    let active = true;
    getDecisionHistory(decision.id)
      .then((data) => {
        if (active) setResult({ key: requestKey, kind: 'ready', data });
      })
      .catch((error: unknown) => {
        if (active) setResult({ key: requestKey, kind: 'error', message: errorMessage(error) });
      });
    return () => {
      active = false;
    };
  }, [decision.id, requestKey]);

  const history: HistoryState =
    result && result.key === requestKey ? result : { kind: 'loading' };

  const liveTiles = tiles.filter((tile) => !tile.deleted_at);
  const currentTile = decision.tile_id
    ? liveTiles.find((tile) => tile.id === decision.tile_id)
    : undefined;
  const swatch = resolveTileColor(currentTile?.color ?? 'inchiostro');
  const hasDistinctSpec =
    Boolean(decision.spec_statement) && decision.spec_statement !== decision.statement;

  const handleTileChange = (event: ChangeEvent<HTMLSelectElement>) => {
    const nextTileId = event.target.value === '' ? null : event.target.value;
    void onMove(decision.id, nextTileId);
  };

  return (
    <aside
      role="dialog"
      aria-label="Decision details"
      style={{
        width: 340,
        maxWidth: '100%',
        background: UI_COLORS.tileSurface,
        border: `2px solid ${swatch.primary}`,
        boxShadow: `3px 3px 0 ${swatch.dark}`,
        padding: 16,
        boxSizing: 'border-box',
        display: 'flex',
        flexDirection: 'column',
        gap: 12,
        color: UI_COLORS.anthracite,
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
          <span
            style={{
              fontSize: 12,
              fontWeight: 600,
              color: swatch.dark,
              background: swatch.surface,
              border: `1px solid ${swatch.primary}`,
              padding: '2px 6px',
            }}
          >
            {currentTile ? currentTile.title : 'Other'}
          </span>
          <span
            style={{
              fontSize: 12,
              fontWeight: 600,
              color: decision.state === 'confirmed' ? UI_COLORS.anthracite : UI_COLORS.terracotta,
            }}
          >
            {STATE_LABELS[decision.state]}
          </span>
          {decision.open_transition_id ? (
            <span
              style={{
                fontSize: 11,
                border: `1px dashed ${UI_COLORS.anthracite}`,
                padding: '1px 5px',
              }}
            >
              To confirm
            </span>
          ) : null}
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          style={{
            background: 'transparent',
            border: `1px solid ${UI_COLORS.anthracite}`,
            cursor: 'pointer',
            padding: '2px 8px',
            fontSize: 12,
          }}
        >
          Close
        </button>
      </div>

      {hasDistinctSpec ? (
        <div>
          <div style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase' }}>
            In specification
          </div>
          <p style={{ margin: '4px 0 0', fontSize: 13 }}>{decision.spec_statement}</p>
        </div>
      ) : null}

      <div>
        <div style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase' }}>
          {decision.spec_statement && !hasDistinctSpec ? 'Specification & current' : 'Current'}
        </div>
        <p style={{ margin: '4px 0 0', fontSize: 14, fontWeight: 500 }}>{decision.statement}</p>
      </div>

      {decision.first_contact_at ? (
        <div style={{ fontSize: 12, fontFamily: 'monospace' }}>
          First contact: {formatDate(decision.first_contact_at)}
        </div>
      ) : null}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <label htmlFor="pawn-move-select" style={{ fontSize: 12, fontWeight: 600 }}>
          Move…
        </label>
        <select
          id="pawn-move-select"
          value={decision.tile_id ?? ''}
          disabled={moving}
          onChange={handleTileChange}
          style={{
            padding: '6px 8px',
            border: `1px solid ${UI_COLORS.anthracite}`,
            background: '#fff',
            fontSize: 13,
          }}
        >
          {liveTiles.map((tile) => (
            <option key={tile.id} value={tile.id}>
              {tile.title}
            </option>
          ))}
          <option value="">Other</option>
        </select>
      </div>

      <div>
        <div style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase', marginBottom: 6 }}>
          History
        </div>
        {history.kind === 'loading' ? <p style={{ margin: 0, fontSize: 12 }}>Loading…</p> : null}
        {history.kind === 'error' ? (
          <p role="alert" style={{ margin: 0, fontSize: 12, color: UI_COLORS.terracotta }}>
            {history.message}
          </p>
        ) : null}
        {history.kind === 'ready' ? (
          history.data.facts.length === 0 ? (
            <p style={{ margin: 0, fontSize: 12 }}>No history recorded yet.</p>
          ) : (
            <ol style={{ margin: 0, paddingLeft: 18, display: 'flex', flexDirection: 'column', gap: 8 }}>
              {history.data.facts.map((fact) => (
                <li key={fact.seq} style={{ fontSize: 12 }}>
                  <div style={{ fontFamily: 'monospace', fontSize: 11, color: '#5f5b55' }}>
                    {formatDate(fact.occurred_at)}
                  </div>
                  <div>{fact.summary}</div>
                  {fact.evidence && fact.evidence.length > 0 ? (
                    <ul style={{ margin: '4px 0 0', paddingLeft: 16 }}>
                      {fact.evidence.map((item, idx) => (
                        <li key={`${fact.seq}-${idx}`} style={{ fontSize: 11 }}>
                          {item.url ? (
                            <a href={item.url} target="_blank" rel="noreferrer">
                              {item.title ?? item.ref}
                            </a>
                          ) : (
                            <span>{item.title ?? item.ref}</span>
                          )}
                          {item.section ? <span> · {item.section}</span> : null}
                          {item.quote ? (
                            <blockquote style={{ margin: '2px 0 0', fontStyle: 'italic' }}>
                              {item.quote}
                            </blockquote>
                          ) : null}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </li>
              ))}
            </ol>
          )
        ) : null}
      </div>
    </aside>
  );
}
