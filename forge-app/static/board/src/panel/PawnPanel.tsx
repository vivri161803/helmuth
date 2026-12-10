import { useEffect, useState, type ChangeEvent } from 'react';
import {
  ApiError,
  getDecisionHistory,
  getPendingTransitions,
  reviewTransition,
  type Decision,
  type DecisionHistoryResponse,
  type DecisionState,
  type PendingTransition,
  type Tile,
} from '../api/client';
import { resolveTileColor, UI_COLORS } from '../board/sprites/palette';
import { RealignPreview } from './RealignPreview';

type PawnPanelProps = {
  decision: Decision;
  tiles: Tile[];
  refreshVersion: number;
  moving?: boolean;
  readOnly?: boolean;
  onMove: (decisionId: string, tileId: string | null) => Promise<void> | void;
  onReviewed?: () => Promise<void> | void;
  onClose: () => void;
};

type HistoryResult =
  | { key: string; kind: 'ready'; data: DecisionHistoryResponse }
  | { key: string; kind: 'error'; message: string };

type HistoryState =
  | { kind: 'loading' }
  | { kind: 'ready'; data: DecisionHistoryResponse }
  | { kind: 'error'; message: string };

type PendingResult =
  | { key: string; kind: 'ready'; transition: PendingTransition | null }
  | { key: string; kind: 'error'; message: string };

const DECISION_STATES: DecisionState[] = [
  'confirmed',
  'challenged',
  'superseded',
  'abandoned',
  'new',
];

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
  readOnly = false,
  onMove,
  onReviewed,
  onClose,
}: PawnPanelProps) {
  const requestKey = `${decision.id}:${refreshVersion}`;
  const pendingKey = decision.open_transition_id
    ? `${decision.id}:${decision.open_transition_id}:${refreshVersion}`
    : null;
  const [result, setResult] = useState<HistoryResult | null>(null);
  const [pendingResult, setPendingResult] = useState<PendingResult | null>(null);
  const [correcting, setCorrecting] = useState(false);
  const [correctedState, setCorrectedState] = useState<DecisionState | ''>('confirmed');
  const [correctedStatement, setCorrectedStatement] = useState('');
  const [correctedTileId, setCorrectedTileId] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);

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

  useEffect(() => {
    if (!pendingKey) return;
    let active = true;
    getPendingTransitions()
      .then((response) => {
        if (!active) return;
        const match = response.items.find((item) => item.decision_id === decision.id) ?? null;
        setPendingResult({ key: pendingKey, kind: 'ready', transition: match });
      })
      .catch((error: unknown) => {
        if (active) {
          setPendingResult({ key: pendingKey, kind: 'error', message: errorMessage(error) });
        }
      });
    return () => {
      active = false;
    };
  }, [decision.id, pendingKey]);

  const history: HistoryState =
    result && result.key === requestKey ? result : { kind: 'loading' };

  const activeTransition =
    pendingKey &&
    pendingResult &&
    pendingResult.key === pendingKey &&
    pendingResult.kind === 'ready'
      ? pendingResult.transition
      : null;
  const pendingError =
    pendingKey &&
    pendingResult &&
    pendingResult.key === pendingKey &&
    pendingResult.kind === 'error'
      ? pendingResult.message
      : null;

  const staleLinks =
    history.kind === 'ready'
      ? history.data.facts
          .filter((fact) => fact.type === 'realignment_stale')
          .flatMap((fact) => fact.evidence ?? [])
      : [];
  const hasStaleRealignment =
    history.kind === 'ready' &&
    history.data.facts.some((fact) => fact.type === 'realignment_stale');

  const liveTiles = tiles.filter((tile) => !tile.deleted_at);
  const currentTile = decision.tile_id
    ? liveTiles.find((tile) => tile.id === decision.tile_id)
    : undefined;
  const swatch = resolveTileColor(currentTile?.color ?? 'inchiostro');
  const hasDistinctSpec =
    Boolean(decision.spec_statement) && decision.spec_statement !== decision.statement;

  const handleTileChange = (event: ChangeEvent<HTMLSelectElement>) => {
    if (readOnly) return;
    const nextTileId = event.target.value === '' ? null : event.target.value;
    void onMove(decision.id, nextTileId);
  };

  const handleReviewError = (error: unknown) => {
    if (
      error instanceof ApiError &&
      error.status === 409 &&
      error.error === 'stale_seq' &&
      error.detail &&
      typeof error.detail === 'object'
    ) {
      if (pendingKey) {
        setPendingResult({
          key: pendingKey,
          kind: 'ready',
          transition: error.detail as PendingTransition,
        });
      }
      setCorrecting(false);
      setReviewError(
        'New evidence arrived while you were reviewing this transition. Please review it again.',
      );
      return;
    }
    setReviewError(errorMessage(error));
  };

  const handleConfirm = async () => {
    if (!activeTransition || readOnly) return;
    setSubmitting(true);
    setReviewError(null);
    try {
      await reviewTransition(activeTransition.transition_id, {
        outcome: 'confirmed',
        expected_seq: activeTransition.last_seq,
      });
      setCorrecting(false);
      await onReviewed?.();
    } catch (error: unknown) {
      handleReviewError(error);
    } finally {
      setSubmitting(false);
    }
  };

  const openCorrection = () => {
    if (!activeTransition || readOnly) return;
    setCorrectedState(activeTransition.to_state);
    setCorrectedStatement(activeTransition.new_statement ?? decision.statement);
    setCorrectedTileId(activeTransition.new_tile_id ?? decision.tile_id ?? '');
    setReviewError(null);
    setCorrecting(true);
  };

  const handleSaveCorrection = async () => {
    if (!activeTransition || readOnly) return;
    setSubmitting(true);
    setReviewError(null);
    try {
      await reviewTransition(activeTransition.transition_id, {
        outcome: 'corrected',
        expected_seq: activeTransition.last_seq,
        state: correctedState === '' ? null : correctedState,
        statement: correctedStatement,
        tile_id: correctedTileId === '' ? null : correctedTileId,
      });
      setCorrecting(false);
      await onReviewed?.();
    } catch (error: unknown) {
      handleReviewError(error);
    } finally {
      setSubmitting(false);
    }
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

      {pendingError ? (
        <p role="alert" style={{ margin: 0, fontSize: 12, color: UI_COLORS.terracotta }}>
          {pendingError}
        </p>
      ) : null}

      {hasStaleRealignment ? (
        <section
          aria-label="Realignment warning"
          style={{
            border: `1px solid ${UI_COLORS.terracotta}`,
            padding: 10,
            fontSize: 12,
            display: 'flex',
            flexDirection: 'column',
            gap: 4,
          }}
        >
          <span>
            An action was taken on a verdict that was later corrected. Check it by hand:
          </span>
          {staleLinks.map((item, idx) =>
            item.url ? (
              <a key={`${item.ref}-${idx}`} href={item.url} target="_blank" rel="noreferrer">
                {item.ref}
              </a>
            ) : (
              <span key={`${item.ref}-${idx}`}>{item.ref}</span>
            ),
          )}
        </section>
      ) : null}

      {!readOnly ? <RealignPreview decision={decision} onExecuted={onReviewed} /> : null}

      {activeTransition ? (
        <section
          aria-label="Pending transition"
          style={{
            border: `1px solid ${UI_COLORS.anthracite}`,
            background: '#fff',
            padding: 10,
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
          }}
        >
          <div style={{ fontSize: 11, fontWeight: 600, textTransform: 'uppercase' }}>
            Proposed change
          </div>
          <div style={{ fontSize: 12 }}>
            {activeTransition.from_state ? STATE_LABELS[activeTransition.from_state] : 'None'}
            {' → '}
            <strong>{STATE_LABELS[activeTransition.to_state]}</strong>
            {' · '}
            <span>{activeTransition.relation}</span>
          </div>
          {activeTransition.new_statement ? (
            <p style={{ margin: 0, fontSize: 12 }}>{activeTransition.new_statement}</p>
          ) : null}
          {activeTransition.evidence && activeTransition.evidence.length > 0 ? (
            <ul style={{ margin: 0, paddingLeft: 16, display: 'flex', flexDirection: 'column', gap: 6 }}>
              {activeTransition.evidence.map((item, idx) => (
                <li key={`${item.ref}-${idx}`} style={{ fontSize: 12 }}>
                  {item.url ? (
                    <a href={item.url} target="_blank" rel="noreferrer">
                      {item.ref}
                    </a>
                  ) : (
                    <span>{item.ref}</span>
                  )}
                  <span> · {item.source}</span>
                  {item.excerpt ? (
                    <blockquote style={{ margin: '2px 0 0', fontStyle: 'italic' }}>
                      {item.excerpt}
                    </blockquote>
                  ) : null}
                </li>
              ))}
            </ul>
          ) : null}
          {reviewError ? (
            <p role="alert" style={{ margin: 0, fontSize: 12, color: UI_COLORS.terracotta }}>
              {reviewError}
            </p>
          ) : null}
          {correcting && !readOnly ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <label htmlFor="pawn-correct-state" style={{ fontSize: 12, fontWeight: 600 }}>
                  State
                </label>
                <select
                  id="pawn-correct-state"
                  value={correctedState}
                  disabled={submitting}
                  onChange={(event) => setCorrectedState(event.target.value as DecisionState | '')}
                  style={{
                    padding: '6px 8px',
                    border: `1px solid ${UI_COLORS.anthracite}`,
                    background: '#fff',
                    fontSize: 13,
                  }}
                >
                  {DECISION_STATES.map((state) => (
                    <option key={state} value={state}>
                      {STATE_LABELS[state]}
                    </option>
                  ))}
                  {decision.origin === 'emerged' ? (
                    <option value="">None (remove from board)</option>
                  ) : null}
                </select>
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <label htmlFor="pawn-correct-statement" style={{ fontSize: 12, fontWeight: 600 }}>
                  Statement
                </label>
                <textarea
                  id="pawn-correct-statement"
                  value={correctedStatement}
                  disabled={submitting}
                  rows={3}
                  onChange={(event) => setCorrectedStatement(event.target.value)}
                  style={{
                    padding: '6px 8px',
                    border: `1px solid ${UI_COLORS.anthracite}`,
                    background: '#fff',
                    fontSize: 13,
                    fontFamily: 'inherit',
                  }}
                />
              </div>
              <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
                <label htmlFor="pawn-correct-tile" style={{ fontSize: 12, fontWeight: 600 }}>
                  Tile
                </label>
                <select
                  id="pawn-correct-tile"
                  value={correctedTileId}
                  disabled={submitting}
                  onChange={(event) => setCorrectedTileId(event.target.value)}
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
              <div style={{ display: 'flex', gap: 8 }}>
                <button
                  type="button"
                  disabled={submitting || correctedStatement.trim() === ''}
                  onClick={() => void handleSaveCorrection()}
                  style={{
                    background: UI_COLORS.anthracite,
                    color: '#fff',
                    border: `1px solid ${UI_COLORS.anthracite}`,
                    cursor: 'pointer',
                    padding: '4px 10px',
                    fontSize: 12,
                  }}
                >
                  Save correction
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => setCorrecting(false)}
                  style={{
                    background: 'transparent',
                    border: `1px solid ${UI_COLORS.anthracite}`,
                    cursor: 'pointer',
                    padding: '4px 10px',
                    fontSize: 12,
                  }}
                >
                  Cancel
                </button>
              </div>
            </div>
          ) : (
            <div style={{ display: 'flex', gap: 8 }}>
              <button
                type="button"
                disabled={submitting || readOnly}
                onClick={() => void handleConfirm()}
                style={{
                  background: UI_COLORS.anthracite,
                  color: '#fff',
                  border: `1px solid ${UI_COLORS.anthracite}`,
                  cursor: submitting || readOnly ? 'default' : 'pointer',
                  padding: '4px 10px',
                  fontSize: 12,
                }}
              >
                Confirm
              </button>
              <button
                type="button"
                disabled={submitting || readOnly}
                onClick={openCorrection}
                style={{
                  background: 'transparent',
                  border: `1px solid ${UI_COLORS.anthracite}`,
                  cursor: submitting || readOnly ? 'default' : 'pointer',
                  padding: '4px 10px',
                  fontSize: 12,
                }}
              >
                Correct
              </button>
            </div>
          )}
        </section>
      ) : null}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <label htmlFor="pawn-move-select" style={{ fontSize: 12, fontWeight: 600 }}>
          Move…
        </label>
        <select
          id="pawn-move-select"
          value={decision.tile_id ?? ''}
          disabled={moving || readOnly}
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
                              {item.ref}
                            </a>
                          ) : (
                            <span>{item.ref}</span>
                          )}
                          <span> · {item.source}</span>
                          {item.excerpt ? (
                            <blockquote style={{ margin: '2px 0 0', fontStyle: 'italic' }}>
                              {item.excerpt}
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
