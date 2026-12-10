import { act, cleanup, fireEvent, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';
import { invokeRemote, type Call } from '../board/boardFixture';
import fixture from '../../../../../fixtures/board_steps.json';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

const baseBoard = fixture as unknown as BoardResponse;
const LAST = (baseBoard.steps ?? []).length - 1;

describe('Timeline reload during play', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });

  afterEach(() => {
    vi.useRealTimers();
    cleanup();
  });

  it('stops play and stays on today when a new board arrives during playback', async () => {
    let boardCalls = 0;
    let resolveJob: (response: { status: number; body: unknown }) => void = () => {};
    const jobPromise = new Promise<{ status: number; body: unknown }>((resolve) => {
      resolveJob = resolve;
    });

    invokeRemote.mockImplementation(async (call: Call) => {
      const method = call.method ?? 'GET';
      if (call.path.startsWith('/api/board') && method === 'GET') {
        boardCalls += 1;
        const copy = JSON.parse(JSON.stringify(baseBoard)) as BoardResponse;
        if (boardCalls === 1) {
          copy.job = { id: 'job-reload', type: 'replay', status: 'running', error: null };
        } else {
          copy.job = null;
        }
        return { status: 200, body: copy };
      }
      if (call.path === '/api/jobs/job-reload' && method === 'GET') {
        return jobPromise;
      }
      return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
    });

    render(<App />);
    await screen.findAllByTestId('pawn');

    const slider = screen.getByRole('slider') as HTMLInputElement;
    fireEvent.change(slider, { target: { value: '0' } });
    expect(slider.value).toBe('0');

    vi.useFakeTimers();
    fireEvent.click(screen.getByRole('button', { name: /^play$/i }));
    expect(screen.getByRole('button', { name: /^pause$/i })).toBeDefined();

    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(slider.value).toBe('1');

    await act(async () => {
      resolveJob({
        status: 200,
        body: {
          id: 'job-reload',
          type: 'replay',
          status: 'done',
          phase: null,
          progress: 100,
          error: null,
          result: null,
        },
      });
      await Promise.resolve();
      await Promise.resolve();
      await Promise.resolve();
    });

    expect(boardCalls).toBe(2);
    expect(slider.value).toBe(String(LAST));
    expect(screen.getByRole('button', { name: /^play$/i })).toBeDefined();
    expect((screen.getByRole('button', { name: 'Refresh' }) as HTMLButtonElement).disabled).toBe(
      false,
    );

    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(slider.value).toBe(String(LAST));
    expect(screen.getByRole('button', { name: /^play$/i })).toBeDefined();
    expect((screen.getByRole('button', { name: 'Refresh' }) as HTMLButtonElement).disabled).toBe(
      false,
    );

    await act(async () => {
      vi.advanceTimersByTime(2500);
    });
    expect(slider.value).toBe(String(LAST));
    expect(screen.getByRole('button', { name: /^play$/i })).toBeDefined();
    const pawns = screen.getAllByTestId('pawn');
    expect(pawns.every((el) => el.getAttribute('draggable') === 'true')).toBe(true);
  });
});
