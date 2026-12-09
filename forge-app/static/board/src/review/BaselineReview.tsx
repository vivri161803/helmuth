import { useEffect, useState } from 'react';
import {
  ApiError,
  getDraft,
  getJob,
  reviewBaseline,
  startExtraction,
  type BoardResponse,
  type DraftItem,
  type JobSummary,
  type ReviewAction,
  type Tile,
} from '../api/client';
import { HexBoard } from '../board/HexBoard';

const POLL_MILLISECONDS = 2000;

const JOB_ERRORS: Record<string, string> = {
  model_unavailable: 'the model provider is unavailable',
  budget_exceeded: 'the daily model spending limit has been reached',
  token_expired: 'the Atlassian token expired, press the button again',
  restart_during_download: 'the backend restarted while downloading, press the button again',
  invalid_repo_token: 'the repository token can no longer read the repository',
  upstream_error: 'Confluence or Bitbucket did not answer',
};

type Props = {
  board: BoardResponse;
  onReload: () => void;
};

type DraftHandlers = {
  actions: Record<string, ReviewAction>;
  activeTiles: Tile[];
  disabled: boolean;
  onAccept: (item: DraftItem) => void;
  onDiscard: (item: DraftItem) => void;
  onMove: (item: DraftItem, tileId: string | null) => void;
};

function isActive(job: JobSummary | null | undefined): job is JobSummary {
  return !!job && (job.status === 'queued' || job.status === 'running');
}

function describeFailure(job: JobSummary): string {
  const code = job.error ?? 'internal_error';
  const reason = JOB_ERRORS[code] ?? 'an unexpected error occurred';
  return `Extraction failed: ${reason} (${code}).`;
}

function describeError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  return 'Helmuth could not reach its backend. Try again.';
}

function effectiveTileId(item: DraftItem, action: ReviewAction | undefined): string | null {
  if (action?.action === 'move') return action.tile_id ?? null;
  return item.tile_id;
}

function JobProgress({ job, onFinished }: { job: JobSummary; onFinished: () => void }) {
  const [progress, setProgress] = useState<number | null>(null);

  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const poll = () => {
      getJob(job.id)
        .then((current) => {
          if (!active) return;
          if (current.status === 'done' || current.status === 'failed') {
            onFinished();
            return;
          }
          setProgress(current.progress);
          timer = setTimeout(poll, POLL_MILLISECONDS);
        })
        .catch(() => {
          if (active) timer = setTimeout(poll, POLL_MILLISECONDS);
        });
    };
    poll();
    return () => {
      active = false;
      if (timer) clearTimeout(timer);
    };
  }, [job.id, onFinished]);

  return (
    <div className="job-progress">
      <p>Extracting decisions from the specification documents…</p>
      {progress === null ? (
        <progress max={100} aria-label="Extraction progress" />
      ) : (
        <>
          <progress max={100} value={progress} aria-label="Extraction progress" />
          <span> {progress}%</span>
        </>
      )}
    </div>
  );
}

function quoteSpan(item: DraftItem): [number, number] | null {
  const start = item.quote_start ?? -1;
  const end = item.quote_end ?? -1;
  if (start >= 0 && end > start && item.chunk_text.slice(start, end) === item.quote) {
    return [start, end];
  }
  const found = item.quote ? item.chunk_text.indexOf(item.quote) : -1;
  return found >= 0 ? [found, found + item.quote.length] : null;
}

function QuotedChunk({ item }: { item: DraftItem }) {
  const span = quoteSpan(item);
  if (!span) {
    return <p className="chunk">{item.chunk_text}</p>;
  }
  const [start, end] = span;
  return (
    <p className="chunk">
      {item.chunk_text.slice(0, start)}
      <mark>{item.chunk_text.slice(start, end)}</mark>
      {item.chunk_text.slice(end)}
    </p>
  );
}

function DraftGroup({
  title,
  items,
  handlers,
}: {
  title: string;
  items: DraftItem[];
  handlers: DraftHandlers;
}) {
  return (
    <section className="draft-group">
      <h2>{title}</h2>
      <ul>
        {items.map((item) => {
          const action = handlers.actions[item.draft_id];
          const tileId = effectiveTileId(item, action);
          const accepted = action?.action === 'accept' || action?.action === 'move';
          const discarded = action?.action === 'discard';
          return (
            <li key={item.draft_id}>
              <strong>{item.decision.statement}</strong>
              <div className="section-path">{item.section_path}</div>
              <QuotedChunk item={item} />
              <div className="draft-controls">
                <button
                  type="button"
                  aria-pressed={accepted}
                  onClick={() => handlers.onAccept(item)}
                  disabled={handlers.disabled}
                >
                  Accept
                </button>
                <button
                  type="button"
                  aria-pressed={discarded}
                  onClick={() => handlers.onDiscard(item)}
                  disabled={handlers.disabled}
                >
                  Discard
                </button>
                <select
                  aria-label="Tile"
                  value={tileId ?? ''}
                  onChange={(event) => handlers.onMove(item, event.target.value || null)}
                  disabled={handlers.disabled}
                >
                  <option value="">Other</option>
                  {handlers.activeTiles.map((tile) => (
                    <option key={tile.id} value={tile.id}>
                      {tile.title}
                    </option>
                  ))}
                </select>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

function DraftList({ items, handlers }: { items: DraftItem[]; handlers: DraftHandlers }) {
  const groups = handlers.activeTiles
    .map((tile) => ({
      tile,
      items: items.filter(
        (item) => effectiveTileId(item, handlers.actions[item.draft_id]) === tile.id,
      ),
    }))
    .filter((group) => group.items.length > 0);
  const known = new Set(handlers.activeTiles.map((tile) => tile.id));
  const other = items.filter((item) => {
    const tileId = effectiveTileId(item, handlers.actions[item.draft_id]);
    return !tileId || !known.has(tileId);
  });
  return (
    <div className="draft">
      {groups.map((group) => (
        <DraftGroup
          key={group.tile.id}
          title={group.tile.title}
          items={group.items}
          handlers={handlers}
        />
      ))}
      {other.length > 0 && <DraftGroup title="Other" items={other} handlers={handlers} />}
    </div>
  );
}

export function BaselineReview({ board, onReload }: Props) {
  const job = board.job;
  const running = isActive(job);
  const [items, setItems] = useState<DraftItem[]>([]);
  const [actions, setActions] = useState<Record<string, ReviewAction>>({});
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (running) return;
    let active = true;
    getDraft()
      .then((draft) => {
        if (!active) return;
        setItems(draft.items);
        setActions({});
        setConfirming(false);
      })
      .catch((failure: unknown) => {
        if (active) setError(describeError(failure));
      });
    return () => {
      active = false;
    };
  }, [running, job?.id]);

  async function extract() {
    setBusy(true);
    setError(null);
    setConfirming(false);
    try {
      await startExtraction();
      onReload();
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  function handleAccept(item: DraftItem) {
    setConfirming(false);
    setError(null);
    setActions((current) => {
      const existing = current[item.draft_id];
      if (existing?.action === 'move') return current;
      return { ...current, [item.draft_id]: { draft_id: item.draft_id, action: 'accept' } };
    });
  }

  function handleDiscard(item: DraftItem) {
    setConfirming(false);
    setError(null);
    setActions((current) => ({
      ...current,
      [item.draft_id]: { draft_id: item.draft_id, action: 'discard' },
    }));
  }

  function handleMove(item: DraftItem, tileId: string | null) {
    setConfirming(false);
    setError(null);
    setActions((current) => ({
      ...current,
      [item.draft_id]: { draft_id: item.draft_id, action: 'move', tile_id: tileId },
    }));
  }

  const unreviewedCount = items.filter(
    (item) => actions[item.draft_id] === undefined && item.status === 'pending',
  ).length;

  async function submitConfirm() {
    setBusy(true);
    setError(null);
    try {
      await reviewBaseline({ items: Object.values(actions), confirm: true });
      setConfirming(false);
      onReload();
    } catch (failure) {
      setConfirming(false);
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  function requestConfirm() {
    setError(null);
    if (unreviewedCount > 0) {
      setConfirming(true);
      return;
    }
    void submitConfirm();
  }

  const failed = job?.status === 'failed';
  const activeTiles = (board.tiles ?? []).filter((tile) => !tile.deleted_at);
  const handlers: DraftHandlers = {
    actions,
    activeTiles,
    disabled: busy,
    onAccept: handleAccept,
    onDiscard: handleDiscard,
    onMove: handleMove,
  };

  return (
    <main>
      <h1>Helmuth (draft board)</h1>
      <HexBoard tiles={board.tiles ?? []} />
      {running && <JobProgress job={job} onFinished={onReload} />}
      {failed && <p role="status">{describeFailure(job)}</p>}
      {!running && (
        <div className="review-actions">
          <button type="button" onClick={extract} disabled={busy}>
            {failed ? 'Retry extraction' : items.length > 0 ? 'Extract again' : 'Extract decisions'}
          </button>
          {!failed && items.length > 0 && (
            <button type="button" onClick={requestConfirm} disabled={busy}>
              Confirm baseline
            </button>
          )}
        </div>
      )}
      {confirming && (
        <div className="confirm-warning" role="dialog" aria-label="Confirm baseline">
          <p>{unreviewedCount} not reviewed will be accepted.</p>
          <button type="button" onClick={() => void submitConfirm()} disabled={busy}>
            Confirm anyway
          </button>
          <button type="button" onClick={() => setConfirming(false)} disabled={busy}>
            Cancel
          </button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {!running && <DraftList items={items} handlers={handlers} />}
    </main>
  );
}
