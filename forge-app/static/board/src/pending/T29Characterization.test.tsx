import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { PendingBanner } from './PendingBanner';

function boardWith(job: Record<string, unknown> | null, budgetExceeded = false): BoardResponse {
  return {
    status: 'active',
    board_project_key: 'HELM',
    job,
    board: {
      id: 'b-1',
      status: 'active',
      is_demo: false,
      jira_project_key: 'HELM',
      repository: null,
      time_zero: '2026-01-01T00:00:00Z',
      last_refresh_at: '2026-02-01T10:00:00Z',
      budget_exceeded: budgetExceeded,
    },
    tiles: [],
    decisions: [],
    pending_count: 0,
    steps: [],
  } as unknown as BoardResponse;
}

function failedRefresh(error: string) {
  return { id: 'job-1', type: 'replay', status: 'failed', error };
}

describe('PendingBanner characterization', () => {
  afterEach(() => cleanup());

  it('keeps the message for a refresh stopped by the model provider', () => {
    render(<PendingBanner board={boardWith(failedRefresh('model_unavailable'))} onReload={() => {}} />);
    expect(screen.getByRole('status').textContent).toBe(
      'The model provider did not answer during the last refresh. Press Refresh to continue from where it stopped.',
    );
  });

  it('keeps the message for a refresh stopped by an expired token', () => {
    render(<PendingBanner board={boardWith(failedRefresh('token_expired'))} onReload={() => {}} />);
    expect(screen.getByRole('status').textContent).toBe(
      'The Atlassian token expired during the last refresh: press Refresh again.',
    );
  });

  it('keeps the message for a refresh stopped during the download', () => {
    render(
      <PendingBanner board={boardWith(failedRefresh('restart_during_download'))} onReload={() => {}} />,
    );
    expect(screen.getByRole('status').textContent).toBe(
      'The last refresh stopped while downloading: press Refresh again.',
    );
  });

  it('shows no spending limit message while the limit is not reached', () => {
    render(<PendingBanner board={boardWith(null)} onReload={() => {}} />);
    expect(screen.queryByText(/spending limit/i)).toBeNull();
    expect(screen.getByRole('button', { name: 'Refresh' })).toBeTruthy();
  });
});
