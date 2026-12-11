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
import { resolveBiome } from '../board/sprites/biomes';
import { UI_COLORS } from '../board/sprites/palette';
import { PixelProgress } from '../loading/PixelProgress';
import { RealignPreview } from './RealignPreview';
import { FirstContactSection } from './FirstContactSection';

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
  challenged: 'Under discussion',
  superseded: 'Superseded',
  abandoned: 'Abandoned',
  new: 'New',
};

const NO_BIOME_FRAME = '#4a4740';

const BIOME_NAMES: Record<string, string> = {
  prateria: 'Grassland',
  foresta: 'Forest',
  montagna: 'Mountain',
  tundra: 'Tundra',
  deserto: 'Desert',
  lava: 'Lava',
  mare: 'Sea',
  palude: 'Swamp',
};

const PAWN_SET_NAMES: Record<string, string> = {
  edifici: 'Buildings',
  alberi: 'Trees',
  cristalli: 'Crystals',
  barche: 'Boats',
  torri: 'Towers',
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
  const [otherTileId, setOtherTileId] = useState('');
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

  const handleUseOtherTile = async () => {
    if (!activeTransition || readOnly || otherTileId === '') return;
    setSubmitting(true);
    setReviewError(null);
    try {
      await reviewTransition(activeTransition.transition_id, {
        outcome: 'corrected',
        expected_seq: activeTransition.last_seq,
        state: activeTransition.to_state,
        statement: activeTransition.new_statement ?? decision.statement,
        tile_id: otherTileId,
      });
      await onReviewed?.();
    } catch (error: unknown) {
      handleReviewError(error);
    } finally {
      setSubmitting(false);
    }
  };

  const struck = decision.state === 'superseded' || decision.state === 'abandoned';
  const specText =
    decision.spec_statement ?? (decision.origin === 'emerged' ? null : decision.statement);
  const sameAsSpec = specText !== null && specText === decision.statement;
  const biome = currentTile ? resolveBiome(currentTile.biome) : null;
  const frame = biome ? biome.frame : NO_BIOME_FRAME;
  const originTile =
    decision.ruin_tile_id && decision.ruin_tile_id !== decision.tile_id
      ? tiles.find((tile) => tile.id === decision.ruin_tile_id)
      : undefined;
  const tileName = currentTile ? currentTile.title : 'Other';
  const tileLine = originTile ? `${originTile.title} → ${tileName}` : tileName;
  const biomeLine = currentTile
    ? `${BIOME_NAMES[currentTile.biome] ?? currentTile.biome} · ${PAWN_SET_NAMES[currentTile.pawn_set] ?? currentTile.pawn_set}`
    : 'No tile';
  const stateBadge =
    decision.state === 'confirmed' || (decision.state === 'abandoned' && decision.accepted_at)
      ? { background: '#ece8e0', color: '#3e3b36' }
      : { background: UI_COLORS.terracottaSoft, color: '#7a2e16' };
  const proposedTile =
    activeTransition?.new_tile_id && activeTransition.new_tile_id !== decision.tile_id
      ? liveTiles.find((tile) => tile.id === activeTransition.new_tile_id)
      : undefined;
  const firstContact = history.kind === 'ready' ? (history.data.first_contact ?? null) : null;

  return (
    <aside
      role="dialog"
      aria-label="Decision details"
      style={{
        width: '100%',
        maxWidth: 440,
        margin: 4,
        background: UI_COLORS.tileSurface,
        border: `3px solid ${UI_COLORS.tileSurface}`,
        boxShadow: [
          `0 -4px 0 0 ${frame}`,
          `0 4px 0 0 ${frame}`,
          `-4px 0 0 0 ${frame}`,
          `4px 0 0 0 ${frame}`,
          `inset 0 0 0 2px ${frame}`,
        ].join(', '),
        boxSizing: 'border-box',
        color: UI_COLORS.anthracite,
      }}
    >
      <div data-testid="pawn-panel-header">
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: 10,
            padding: '10px 12px',
            background: frame,
            color: UI_COLORS.tileSurface,
          }}
        >
          <div style={{ flex: 1, minWidth: 0 }}>
            <div
              className="hm-mono"
              style={{ fontSize: 11, letterSpacing: '0.06em', textTransform: 'uppercase', opacity: 0.9 }}
            >
              {tileLine}
            </div>
            <div style={{ fontWeight: 600, fontSize: 13 }}>{biomeLine}</div>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close"
            style={{
              flex: 'none',
              minHeight: 32,
              padding: '0 10px',
              border: `2px solid ${UI_COLORS.tileSurface}`,
              background: 'transparent',
              color: UI_COLORS.tileSurface,
              cursor: 'pointer',
              font: 'inherit',
              fontSize: 12,
              fontWeight: 600,
            }}
          >
            Close
          </button>
        </div>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: 10,
            flexWrap: 'wrap',
            padding: '14px 18px 0',
          }}
        >
          <span style={{ fontSize: 12, fontWeight: 600, padding: '3px 10px', ...stateBadge }}>
            {STATE_LABELS[decision.state]}
          </span>
          {decision.open_transition_id ? (
            <span
              style={{
                fontSize: 12,
                fontWeight: 600,
                padding: '2px 8px',
                border: `2px dashed ${UI_COLORS.terracottaText}`,
                color: '#7a2e16',
              }}
            >
              To confirm
            </span>
          ) : null}
        </div>
      </div>

      <div
        style={{
          padding: '14px 18px 18px',
          display: 'flex',
          flexDirection: 'column',
          gap: 14,
        }}
      >
      <div>
        <div className="hm-eyebrow">In the spec</div>
        {specText === null ? (
          <p style={{ margin: '4px 0 0', fontSize: 15, color: UI_COLORS.muted }}>
            Not in the spec
          </p>
        ) : (
          <p
            style={{
              margin: '4px 0 0',
              fontSize: 17,
              fontWeight: 500,
              color: struck ? '#7a766e' : UI_COLORS.anthracite,
              textDecoration: struck ? 'line-through' : undefined,
            }}
          >
            {specText}
          </p>
        )}
      </div>

      <div>
        <div className="hm-eyebrow" style={{ color: UI_COLORS.terracottaText }}>
          Today in the work
        </div>
        {sameAsSpec ? (
          <p style={{ margin: '4px 0 0', fontSize: 15, color: UI_COLORS.muted }}>
            Same as the spec
          </p>
        ) : (
          <p style={{ margin: '4px 0 0', fontSize: 17, fontWeight: 500 }}>{decision.statement}</p>
        )}
      </div>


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
            borderRadius: 8,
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

      {activeTransition ? (
        <section
          aria-label="Pending transition"
          style={{
            border: `1px dashed ${UI_COLORS.anthracite}`,
            borderRadius: 8,
            background: '#fff',
            padding: 12,
            display: 'flex',
            flexDirection: 'column',
            gap: 8,
          }}
        >
          <div className="hm-eyebrow">Proposed change</div>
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
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
            {proposedTile ? (
              <p style={{ margin: 0, fontSize: 13, fontWeight: 600 }}>
                {`Moved automatically to ${proposedTile.title}. Is that right?`}
              </p>
            ) : null}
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
            {proposedTile ? (
              <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
                <select
                  aria-label="Or choose another tile"
                  className="hm-field"
                  value={otherTileId}
                  disabled={submitting || readOnly}
                  onChange={(event) => setOtherTileId(event.target.value)}
                >
                  <option value="">Choose a tile</option>
                  {liveTiles
                    .filter((tile) => tile.id !== proposedTile.id)
                    .map((tile) => (
                      <option key={tile.id} value={tile.id}>
                        {tile.title}
                      </option>
                    ))}
                </select>
                <button
                  type="button"
                  className="hm-btn"
                  disabled={submitting || readOnly || otherTileId === ''}
                  onClick={() => void handleUseOtherTile()}
                >
                  Use this tile
                </button>
              </div>
            ) : null}
            </div>
          )}
        </section>
      ) : null}

      <div>
        <div className="hm-eyebrow">History</div>
        <div style={{ marginTop: 2, fontSize: 12, color: UI_COLORS.muted }}>
          How it changed, with sources
        </div>
        <div style={{ marginTop: 8 }}>
          {history.kind === 'loading' ? (
            <PixelProgress label="Reading the history" />
          ) : null}
          {history.kind === 'error' ? (
            <p role="alert" style={{ margin: 0, fontSize: 12, color: UI_COLORS.terracotta }}>
              {history.message}
            </p>
          ) : null}
          {history.kind === 'ready' ? (
            history.data.facts.length === 0 ? (
              <p style={{ margin: 0, fontSize: 12, color: UI_COLORS.muted }}>
                No history recorded yet.
              </p>
            ) : (
              <ol style={{ margin: 0, padding: 0, listStyle: 'none' }}>
                {history.data.facts.map((fact) => (
                  <li
                    key={fact.seq}
                    style={{
                      display: 'grid',
                      gridTemplateColumns: '84px minmax(0, 1fr)',
                      gap: 10,
                      padding: '10px 0',
                      borderTop: '1px solid #ece8e0',
                    }}
                  >
                    <div
                      className="hm-mono"
                      style={{ fontSize: 11, color: UI_COLORS.muted, paddingTop: 2 }}
                    >
                      {formatDate(fact.occurred_at)}
                    </div>
                    <div>
                      <div style={{ fontSize: 13, color: '#3e3b36' }}>{fact.summary}</div>
                      {fact.evidence && fact.evidence.length > 0 ? (
                        <ul
                          style={{
                            margin: '6px 0 0',
                            padding: 0,
                            listStyle: 'none',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: 6,
                          }}
                        >
                          {fact.evidence.map((item, idx) => (
                            <li key={`${fact.seq}-${idx}`} style={{ fontSize: 11 }}>
                              {item.url ? (
                                <a
                                  className="hm-chip"
                                  href={item.url}
                                  target="_blank"
                                  rel="noreferrer"
                                >
                                  {item.ref}
                                </a>
                              ) : (
                                <span className="hm-chip">{item.ref}</span>
                              )}
                              <span style={{ color: UI_COLORS.muted }}> · {item.source}</span>
                              {item.excerpt ? (
                                <blockquote
                                  style={{
                                    margin: '4px 0 0',
                                    fontStyle: 'italic',
                                    color: '#3e3b36',
                                  }}
                                >
                                  {item.excerpt}
                                </blockquote>
                              ) : null}
                            </li>
                          ))}
                        </ul>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ol>
            )
          ) : null}
        </div>
      </div>

      {!readOnly ? <RealignPreview decision={decision} onExecuted={onReviewed} /> : null}

      <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
        <label htmlFor="pawn-move-select" className="hm-eyebrow">
          Move to another tile
        </label>
        <select
          id="pawn-move-select"
          className="hm-field"
          value={decision.tile_id ?? ''}
          disabled={moving || readOnly}
          onChange={handleTileChange}
        >
          {liveTiles.map((tile) => (
            <option key={tile.id} value={tile.id}>
              {tile.title}
            </option>
          ))}
          <option value="">Other</option>
        </select>
      </div>
      {decision.first_contact_at ? (
        <FirstContactSection date={decision.first_contact_at} detail={firstContact} frame={frame} />
      ) : null}
      </div>
    </aside>
  );
}
