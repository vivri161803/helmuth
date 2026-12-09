import { useEffect, useState } from 'react';
import {
  ApiError,
  getDraft,
  getJob,
  startExtraction,
  type BoardResponse,
  type DraftItem,
  type JobSummary,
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

function DraftGroup({ title, items }: { title: string; items: DraftItem[] }) {
  return (
    <section className="draft-group">
      <h2>{title}</h2>
      <ul>
        {items.map((item) => (
          <li key={item.draft_id}>
            <strong>{item.decision.statement}</strong>
            <div className="section-path">{item.section_path}</div>
            <QuotedChunk item={item} />
          </li>
        ))}
      </ul>
    </section>
  );
}

function DraftList({ items, tiles }: { items: DraftItem[]; tiles: Tile[] }) {
  const groups = tiles
    .map((tile) => ({ tile, items: items.filter((item) => item.tile_id === tile.id) }))
    .filter((group) => group.items.length > 0);
  const known = new Set(tiles.map((tile) => tile.id));
  const other = items.filter((item) => !item.tile_id || !known.has(item.tile_id));
  return (
    <div className="draft">
      {groups.map((group) => (
        <DraftGroup key={group.tile.id} title={group.tile.title} items={group.items} />
      ))}
      {other.length > 0 && <DraftGroup title="Other" items={other} />}
    </div>
  );
}

export function BaselineReview({ board, onReload }: Props) {
  const job = board.job;
  const running = isActive(job);
  const [items, setItems] = useState<DraftItem[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (running) return;
    let active = true;
    getDraft()
      .then((draft) => {
        if (active) setItems(draft.items);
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
    try {
      await startExtraction();
      onReload();
    } catch (failure) {
      setError(describeError(failure));
    } finally {
      setBusy(false);
    }
  }

  const failed = job?.status === 'failed';
  return (
    <main>
      <h1>Helmuth (draft board)</h1>
      <HexBoard tiles={board.tiles ?? []} />
      {running && <JobProgress job={job} onFinished={onReload} />}
      {failed && <p role="status">{describeFailure(job)}</p>}
      {!running && (
        <button type="button" onClick={extract} disabled={busy}>
          {failed ? 'Retry extraction' : items.length > 0 ? 'Extract again' : 'Extract decisions'}
        </button>
      )}
      {error && <p role="alert">{error}</p>}
      {!running && <DraftList items={items} tiles={board.tiles ?? []} />}
    </main>
  );
}
