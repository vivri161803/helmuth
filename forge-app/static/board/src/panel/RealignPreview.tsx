import { useState, type CSSProperties } from 'react';
import {
  ApiError,
  executeRealignment,
  previewRealignment,
  type Decision,
  type RealignKind,
  type RealignPreviewResponse,
} from '../api/client';
import { UI_COLORS } from '../board/sprites/palette';
import { PixelProgress } from '../loading/PixelProgress';

type RealignPreviewProps = {
  decision: Decision;
  specWritable?: boolean;
  onExecuted?: () => Promise<void> | void;
};

type DiffLine = { op: 'equal' | 'delete' | 'insert'; text: string };

type SpecBody = {
  page_title?: string;
  page_version?: number;
  diff?: DiffLine[];
  model_generated?: boolean;
  drops_formatting?: boolean;
};

type TicketBody = {
  summary?: string;
  description?: string;
  issue_type?: string;
  project_key?: string;
  assignee_name?: string | null;
};

const ACTIONS_BY_STATE: Record<Decision['state'], RealignKind[]> = {
  confirmed: [],
  superseded: ['update_spec', 'open_ticket', 'accept'],
  abandoned: ['update_spec', 'open_ticket', 'accept'],
  new: ['update_spec', 'open_ticket', 'accept'],
  challenged: ['open_ticket', 'accept'],
};

const SUGGESTED_BY_STATE: Partial<Record<Decision['state'], RealignKind>> = {
  superseded: 'update_spec',
  abandoned: 'update_spec',
  new: 'accept',
  challenged: 'open_ticket',
};

const ACTION_LABELS: Record<RealignKind, string> = {
  update_spec: 'Update the spec',
  open_ticket: 'Open ticket',
  accept: 'Accept',
};

const ACTION_DESCRIPTIONS: Record<RealignKind, string> = {
  update_spec: 'The spec page gets the new paragraph. You review the change first.',
  open_ticket: 'The work goes back toward the spec.',
  accept: 'The work becomes the reference. The spec is not changed.',
};

const DIFF_STYLES: Record<DiffLine['op'], CSSProperties> = {
  equal: {},
  delete: { textDecoration: 'line-through', color: UI_COLORS.terracottaText },
  insert: { textDecoration: 'underline', fontWeight: 600 },
};

function canUpdateSpec(decision: Decision, specWritable: boolean): boolean {
  if (!specWritable) return false;
  return decision.state === 'new' || decision.source?.kind === 'confluence';
}

export function realignActions(decision: Decision, specWritable = true): RealignKind[] {
  const reviewed = !decision.open_transition_id && Boolean(decision.last_transition_id);
  const inDrift = decision.state !== 'confirmed' && !decision.accepted_at;
  if (!reviewed || !inDrift) return [];
  return ACTIONS_BY_STATE[decision.state].filter(
    (kind) => kind !== 'update_spec' || canUpdateSpec(decision, specWritable),
  );
}

function failureMessage(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'The action could not be completed.';
}

export function RealignPreview({ decision, specWritable = true, onExecuted }: RealignPreviewProps) {
  const [mode, setMode] = useState<RealignKind | null>(null);
  const [reason, setReason] = useState('');
  const [ticket, setTicket] = useState<RealignPreviewResponse | null>(null);
  const [busy, setBusy] = useState(false);
  const [failure, setFailure] = useState<string | null>(null);

  const actions = realignActions(decision, specWritable);
  const transitionId = decision.last_transition_id;
  if (actions.length === 0 || !transitionId) return null;
  const suggested = SUGGESTED_BY_STATE[decision.state];

  const reset = () => {
    setMode(null);
    setReason('');
    setTicket(null);
    setFailure(null);
  };

  const startPreview = async (kind: 'open_ticket' | 'update_spec') => {
    setMode(kind);
    setTicket(null);
    setFailure(null);
    setBusy(true);
    try {
      setTicket(
        await previewRealignment({
          kind,
          decision_id: decision.id,
          transition_id: transitionId,
        }),
      );
    } catch (error: unknown) {
      setFailure(failureMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const startAccept = () => {
    setMode('accept');
    setTicket(null);
    setFailure(null);
  };

  const confirm = async () => {
    if (busy || !mode) return;
    if (mode === 'accept' && reason.trim() === '') return;
    if (mode !== 'accept' && !ticket) return;
    setBusy(true);
    setFailure(null);
    try {
      const preview =
        mode === 'accept'
          ? await previewRealignment({
              kind: 'accept',
              decision_id: decision.id,
              transition_id: transitionId,
              reason: reason.trim(),
            })
          : ticket;
      if (!preview) return;
      await executeRealignment(preview.preview_id);
      reset();
      await onExecuted?.();
    } catch (error: unknown) {
      if (error instanceof ApiError && error.error === 'stale_page_version') setTicket(null);
      setFailure(failureMessage(error));
    } finally {
      setBusy(false);
    }
  };

  const specBody = (ticket?.body ?? {}) as SpecBody;
  const ticketBody = (ticket?.body ?? {}) as TicketBody;
  const canConfirm =
    !busy && (mode === 'accept' ? reason.trim() !== '' : mode !== null && !!ticket);

  return (
    <section
      aria-label="Realign"
      style={{
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
      }}
    >
      <div className="hm-eyebrow">Realign</div>
      <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
        {actions.map((kind) => {
          const isSuggested = kind === suggested;
          const descriptionId = `realign-${decision.id}-${kind}`;
          return (
            <div
              key={kind}
              style={{
                padding: '10px 14px',
                borderRadius: 8,
                border: `1px solid ${isSuggested ? UI_COLORS.terracotta : '#cfc9bd'}`,
                background: isSuggested ? UI_COLORS.terracottaSoft : UI_COLORS.tileSurface,
                outline: mode === kind ? `2px solid ${UI_COLORS.anthracite}` : undefined,
                display: 'flex',
                flexDirection: 'column',
                gap: 4,
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                <button
                  type="button"
                  className={isSuggested ? 'hm-btn hm-btn-accent' : 'hm-btn'}
                  disabled={busy}
                  aria-pressed={mode === kind}
                  aria-describedby={descriptionId}
                  onClick={() => (kind === 'accept' ? startAccept() : void startPreview(kind))}
                  style={{ fontWeight: 600 }}
                >
                  {ACTION_LABELS[kind]}
                </button>
                {isSuggested ? (
                  <span style={{ fontSize: 12, color: UI_COLORS.terracottaText }}>suggested</span>
                ) : null}
              </div>
              <span id={descriptionId} style={{ fontSize: 12, color: UI_COLORS.muted }}>
                {ACTION_DESCRIPTIONS[kind]}
              </span>
            </div>
          );
        })}
      </div>

      {mode === 'accept' ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 4 }}>
          <label htmlFor="realign-reason" className="hm-eyebrow">
            Reason
          </label>
          <textarea
            id="realign-reason"
            value={reason}
            disabled={busy}
            rows={3}
            onChange={(event) => setReason(event.target.value)}
            className="hm-field"
          />
        </div>
      ) : null}

      {mode === 'open_ticket' && busy && !ticket ? (
        <PixelProgress label="Preparing the ticket…" />
      ) : null}

      {mode === 'update_spec' && busy && !ticket ? (
        <PixelProgress label="Preparing the new paragraph…" />
      ) : null}

      {mode === 'update_spec' && ticket ? (
        <div
          style={{
            border: '1px solid #dcd6cb',
            borderRadius: 8,
            padding: 12,
            display: 'flex',
            flexDirection: 'column',
            gap: 6,
            fontSize: 12,
          }}
        >
          <div style={{ color: UI_COLORS.muted }}>
            Change to {specBody.page_title} (version {specBody.page_version})
          </div>
          {specBody.model_generated ? (
            <div style={{ color: UI_COLORS.terracottaText }}>
              Model-generated text: check it before you confirm.
            </div>
          ) : null}
          {specBody.drops_formatting ? (
            <div style={{ color: UI_COLORS.terracottaText }}>
              This paragraph has links or formatting that the new text will not keep.
            </div>
          ) : null}
          <p style={{ margin: 0, fontSize: 13, color: '#3e3b36' }}>
            {(specBody.diff ?? []).map((line, index) => (
              <span key={index} style={DIFF_STYLES[line.op]}>
                {line.text}{' '}
              </span>
            ))}
          </p>
        </div>
      ) : null}

      {mode === 'open_ticket' && ticket ? (
        <div
          style={{
            border: '1px solid #dcd6cb',
            borderRadius: 8,
            padding: 12,
            display: 'flex',
            flexDirection: 'column',
            gap: 4,
            fontSize: 12,
          }}
        >
          <div style={{ color: UI_COLORS.muted }}>
            New {ticketBody.issue_type ?? 'issue'} in {ticketBody.project_key}
          </div>
          <strong style={{ fontSize: 14 }}>{ticketBody.summary}</strong>
          <p style={{ margin: 0, whiteSpace: 'pre-wrap', fontSize: 13, color: '#3e3b36' }}>
            {ticketBody.description}
          </p>
          <div style={{ color: UI_COLORS.muted }}>
            {ticketBody.assignee_name ? `Assignee: ${ticketBody.assignee_name}` : 'Unassigned'}
          </div>
        </div>
      ) : null}

      {failure ? (
        <p role="alert" style={{ margin: 0, fontSize: 12, color: UI_COLORS.terracotta }}>
          {failure}
        </p>
      ) : null}

      {mode ? (
        <div style={{ display: 'flex', gap: 8 }}>
          <button
            type="button"
            className="hm-btn hm-btn-primary"
            disabled={!canConfirm}
            onClick={() => void confirm()}
          >
            Confirm action
          </button>
          <button type="button" className="hm-btn" disabled={busy} onClick={reset}>
            Cancel
          </button>
        </div>
      ) : null}
    </section>
  );
}
