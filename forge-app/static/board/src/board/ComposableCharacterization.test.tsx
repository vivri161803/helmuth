import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';
import { install, invokeRemote, makeDecision, type Call } from './boardFixture';
import fixture from '../../../../../fixtures/board_steps.json';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

const stepsBoard = fixture as unknown as BoardResponse;

describe('Board characterization before T24', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('a bench pawn with a proposed tile shows the title of that tile', async () => {
    install({
      decisions: [
        makeDecision('d1', {
          tile_id: null,
          slot: null,
          pending_tile_id: 't-data',
          open_transition_id: 'tr-1',
        }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const bench = screen.getByTestId('bench');
    expect(within(bench).getByText('Data model')).toBeTruthy();
  });

  it('pawns are not draggable when the timeline shows a past step', async () => {
    invokeRemote.mockImplementation(async (call: Call) => {
      if (call.path.startsWith('/api/board')) {
        return { status: 200, body: JSON.parse(JSON.stringify(stepsBoard)) };
      }
      return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.change(screen.getByRole('slider'), { target: { value: '1' } });
    for (const pawn of screen.getAllByTestId('pawn')) {
      expect(pawn.getAttribute('draggable')).toBe('false');
    }
  });
});
