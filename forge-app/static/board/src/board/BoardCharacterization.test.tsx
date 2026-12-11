import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';
import { install, invokeRemote, makeDecision, type Call } from './boardFixture';
import fixture from '../../../../../fixtures/board_steps.json';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

const stepsBoard = fixture as unknown as BoardResponse;

function installSteps() {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return { status: 200, body: JSON.parse(JSON.stringify(stepsBoard)) };
    }
    if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path) && method === 'GET') {
      return { status: 200, body: { decision: {}, facts: [], pending: [] } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function pawnOf(id: string): HTMLElement {
  const found = screen
    .getAllByTestId('pawn')
    .find((el) => el.getAttribute('data-decision-id') === id);
  if (!found) throw new Error(`pawn ${id} not rendered`);
  return found;
}

describe('Board characterization before T22', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('clicking a day bar moves the slider to the last step of that day', async () => {
    installSteps();
    render(<App />);
    await screen.findAllByTestId('pawn');
    const bars = screen.getAllByTestId('timeline-day');
    fireEvent.click(bars[0]);
    const slider = screen.getByRole('slider') as HTMLInputElement;
    await waitFor(() => expect(slider.value).toBe('0'));
    fireEvent.click(bars[1]);
    await waitFor(() => expect(slider.value).toBe('2'));
  });

  it('pressing Enter on a pawn opens its panel', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.keyDown(pawnOf('d1'), { key: 'Enter' });
    const panel = await screen.findByRole('dialog');
    expect(within(panel).getAllByText('Statement d1').length).toBeGreaterThan(0);
  });

  it('the Close button of the panel closes it', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.click(pawnOf('d1'));
    const panel = await screen.findByRole('dialog');
    fireEvent.click(within(panel).getByRole('button', { name: 'Close' }));
    await waitFor(() => expect(screen.queryByRole('dialog')).toBeNull());
  });

  it('a pawn on a tile keeps its tile and slot attributes', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-data', slot: 2 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const pawn = pawnOf('d1');
    expect(pawn.getAttribute('data-tile-id')).toBe('t-data');
    expect(pawn.getAttribute('data-slot')).toBe('2');
    expect(pawn.closest('.hex-tile')?.getAttribute('data-tile-id')).toBe('t-data');
  });
});
