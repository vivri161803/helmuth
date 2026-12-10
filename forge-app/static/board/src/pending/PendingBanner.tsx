import { useState } from 'react';
import { ApiError, startRefresh, type BoardResponse, type JobSummary } from '../api/client';
import { JobProgress } from '../jobs/JobProgress';

const REFRESH_FAILURES: Record<string, string> = {
  restart_during_download: 'The last refresh stopped while downloading: press Refresh again.',
  token_expired: 'The Atlassian token expired during the last refresh: press Refresh again.',
  model_unavailable:
    'The model provider did not answer during the last refresh. Press Refresh to continue from where it stopped.',
  budget_exceeded:
    'The daily model spending limit stopped the last refresh. It continues from where it stopped tomorrow.',
};

type Props = {
  board: BoardResponse;
  onReload: () => void;
  readOnly?: boolean;
};

function formatDate(value: string): string {
  return new Date(value).toLocaleString('en-GB', {
    timeZone: 'UTC',
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

function isActive(job: JobSummary | null | undefined): boolean {
  return !!job && job.type === 'replay' && (job.status === 'queued' || job.status === 'running');
}

function failure(job: JobSummary | null | undefined): string | null {
  if (!job || job.type !== 'replay' || job.status !== 'failed') return null;
  return REFRESH_FAILURES[job.error ?? ''] ?? `The last refresh failed (${job.error ?? 'unknown error'}).`;
}

export function PendingBanner({ board, onReload, readOnly = false }: Props) {
  const [started, setStarted] = useState<JobSummary | null>(null);
  const [error, setError] = useState<string | null>(null);
  const running = started ?? (isActive(board.job) ? (board.job ?? null) : null);
  const lastRefresh = board.board?.last_refresh_at;
  const pending = board.pending_count ?? 0;
  const stopped = running ? null : failure(board.job);

  async function refresh() {
    if (readOnly) return;
    setError(null);
    try {
      const { job_id } = await startRefresh();
      setStarted({ id: job_id, type: 'replay', status: 'queued', error: null });
    } catch (failed) {
      setError(failed instanceof ApiError ? failed.message : 'Helmuth could not start the refresh.');
    }
  }

  function finished() {
    setStarted(null);
    onReload();
  }

  return (
    <section className="pending-banner" style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
      <button type="button" onClick={refresh} disabled={!!running || readOnly}>
        Refresh
      </button>
      <span style={{ fontFamily: 'ui-monospace, monospace' }}>
        {lastRefresh ? `Last refresh: ${formatDate(lastRefresh)}` : 'Not refreshed yet'}
      </span>
      <strong style={{ fontFamily: 'ui-monospace, monospace' }}>{pending} to confirm</strong>
      {board.board?.budget_exceeded ? <span>Daily model spending limit reached.</span> : null}
      {running ? <JobProgress job={running} onFinished={finished} label="Refreshing the board…" /> : null}
      {stopped ? <p role="status">{stopped}</p> : null}
      {error ? <p role="alert">{error}</p> : null}
    </section>
  );
}
