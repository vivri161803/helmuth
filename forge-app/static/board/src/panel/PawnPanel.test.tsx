import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { bridgeMock, install, invokeRemote, makeDecision, moveCalls } from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

async function openPanel(id: string): Promise<HTMLElement> {
  await screen.findAllByTestId('pawn');
  const el = screen
    .getAllByTestId('pawn')
    .find((p) => p.getAttribute('data-decision-id') === id) as HTMLElement;
  fireEvent.click(el);
  return screen.findByRole('dialog');
}

describe('PawnPanel', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T4-A3 il pannello offre lo spostamento da tastiera e chiama move', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    const panel = await openPanel('d1');
    const selector = within(panel).getByRole('combobox', { name: /move/i });
    fireEvent.change(selector, { target: { value: 't-api' } });
    await waitFor(() => expect(moveCalls()).toHaveLength(1));
    expect(moveCalls()[0].path).toBe('/api/decisions/d1/move');
    expect(moveCalls()[0].body).toEqual({ tile_id: 't-api' });
  });

  it('T4-A3 dopo lo spostamento da pannello la pedina sta nella nuova tile', async () => {
    install({ decisions: [makeDecision('d1', { tile_id: 't-arch', slot: 0 })] });
    render(<App />);
    const panel = await openPanel('d1');
    fireEvent.change(within(panel).getByRole('combobox', { name: /move/i }), {
      target: { value: 't-api' },
    });
    await waitFor(() => {
      const el = screen
        .getAllByTestId('pawn')
        .find((p) => p.getAttribute('data-decision-id') === 'd1') as HTMLElement;
      expect(el.getAttribute('data-tile-id')).toBe('t-api');
    });
  });

  it('T4-A3 il pannello mostra testo nella spec, testo attuale e la cronologia con lo spostamento', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          state: 'superseded',
          statement: 'Events go through RabbitMQ',
          spec_statement: 'Events go through Kafka',
        }),
      ],
      history: {
        decision: { id: 'd1', statement: 'Events go through RabbitMQ' },
        facts: [
          { seq: 1, type: 'decision_created', occurred_at: '2026-01-01T00:00:00Z', actor: 'system', summary: 'Decision created from the specification.', evidence: [] },
          { seq: 2, type: 'decision_moved', occurred_at: '2026-02-01T00:00:00Z', actor: 'account-1', summary: 'Moved to another tile by a person.', evidence: [] },
        ],
        pending: [],
      },
    });
    render(<App />);
    const panel = await openPanel('d1');
    expect(await within(panel).findByText('Events go through Kafka')).toBeTruthy();
    expect(within(panel).getByText('Events go through RabbitMQ')).toBeTruthy();
    expect(await within(panel).findByText('Moved to another tile by a person.')).toBeTruthy();
    expect(within(panel).getByText('Decision created from the specification.')).toBeTruthy();
    const historyCalls = invokeRemote.mock.calls
      .map((c) => c[0] as { path: string })
      .filter((c) => c.path === '/api/decisions/d1/history');
    expect(historyCalls.length).toBeGreaterThan(0);
  });
});
