import { cleanup, render, screen } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { install, invokeRemote, makeDecision } from './boardFixture';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

async function pawn(id: string): Promise<HTMLElement> {
  await screen.findAllByTestId('pawn');
  const found = screen
    .getAllByTestId('pawn')
    .find((element) => element.getAttribute('data-decision-id') === id);
  if (!found) throw new Error(`pawn ${id} not rendered`);
  return found;
}

describe('Pawn', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T4-A2 confirmed: sprite without accent and not provisional', async () => {
    install({ decisions: [makeDecision('d1', { state: 'confirmed' })] });
    render(<App />);
    const el = await pawn('d1');
    expect(el.getAttribute('data-state')).toBe('confirmed');
    expect(el.getAttribute('data-accent')).toBe('false');
    expect(el.getAttribute('data-provisional')).toBe('false');
    expect(el.getAttribute('data-ruin')).toBe('false');
  });

  it('T4-A2 under discussion: accent with blinking pixel', async () => {
    install({ decisions: [makeDecision('d1', { state: 'challenged' })] });
    render(<App />);
    const el = await pawn('d1');
    expect(el.getAttribute('data-state')).toBe('challenged');
    expect(el.getAttribute('data-accent')).toBe('true');
    expect(el.getAttribute('data-ruin')).toBe('false');
  });

  it('T4-A2 superseded: accent border and new text in the aria-label', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          state: 'superseded',
          statement: 'Events go through RabbitMQ',
          spec_statement: 'Events go through Kafka',
        }),
      ],
    });
    render(<App />);
    const el = await pawn('d1');
    expect(el.getAttribute('data-state')).toBe('superseded');
    expect(el.getAttribute('data-accent')).toBe('true');
    expect(el.getAttribute('data-ruin')).toBe('false');
    expect(el.getAttribute('aria-label')).toContain('Events go through RabbitMQ');
  });

  it('T4-A2 abandoned: clickable grey ruin', async () => {
    install({
      decisions: [makeDecision('d1', { state: 'abandoned', accepted_at: null })],
    });
    render(<App />);
    const el = await pawn('d1');
    expect(el.getAttribute('data-state')).toBe('abandoned');
    expect(el.getAttribute('data-ruin')).toBe('true');
    expect(el.getAttribute('role')).toBe('button');
  });

  it('T4-A2 abandoned and accepted: ruin without accent', async () => {
    install({
      decisions: [makeDecision('d1', { state: 'abandoned', accepted_at: '2026-03-01T00:00:00Z' })],
    });
    render(<App />);
    const el = await pawn('d1');
    expect(el.getAttribute('data-ruin')).toBe('true');
    expect(el.getAttribute('data-accent')).toBe('false');
  });

  it('T4-A2 new: accent border and blinking pixel', async () => {
    install({
      decisions: [makeDecision('d1', { state: 'new', origin: 'emerged', accepted_at: null })],
    });
    render(<App />);
    const el = await pawn('d1');
    expect(el.getAttribute('data-state')).toBe('new');
    expect(el.getAttribute('data-accent')).toBe('true');
    expect(el.getAttribute('data-ruin')).toBe('false');
  });

  it('T4-A2 provisional: same state plus dashed to-confirm frame', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          state: 'challenged',
          open_transition_id: 'tr-1',
          pending_state: 'superseded',
        }),
        makeDecision('d2', { slot: 1 }),
      ],
    });
    render(<App />);
    const provisional = await pawn('d1');
    expect(provisional.getAttribute('data-state')).toBe('challenged');
    expect(provisional.getAttribute('data-provisional')).toBe('true');
    expect((await pawn('d2')).getAttribute('data-provisional')).toBe('false');
  });

  it('T4-A2 superseded and moved to another tile: ruin in the origin slot', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          state: 'superseded',
          tile_id: 't-data',
          slot: 0,
          ruin_tile_id: 't-arch',
          ruin_slot: 2,
        }),
      ],
    });
    render(<App />);
    await pawn('d1');
    const ruins = screen.getAllByTestId('ruin');
    expect(ruins).toHaveLength(1);
    expect(ruins[0].getAttribute('data-tile-id')).toBe('t-arch');
    expect(ruins[0].getAttribute('data-slot')).toBe('2');
    expect((await pawn('d1')).getAttribute('data-tile-id')).toBe('t-data');
  });

  it('T4-A2 without an origin ruin no ruin element appears', async () => {
    install({ decisions: [makeDecision('d1', { state: 'superseded' })] });
    render(<App />);
    await pawn('d1');
    expect(screen.queryAllByTestId('ruin')).toHaveLength(0);
  });
});
