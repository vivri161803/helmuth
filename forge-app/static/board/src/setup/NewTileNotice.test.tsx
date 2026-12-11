import { cleanup, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote, makeDecision, makeTiles, type Call } from '../board/boardFixture';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

function install(createStatus = 200) {
  const tiles = makeTiles();
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return {
        status: 200,
        body: {
          status: 'active',
          board_project_key: 'HELM',
          job: null,
          board: {
            id: 'b-1',
            status: 'active',
            is_demo: false,
            jira_project_key: 'HELM',
            repository: null,
            time_zero: '2026-01-01T00:00:00Z',
            last_refresh_at: null,
            budget_exceeded: false,
          },
          tiles,
          decisions: [makeDecision('d-1', { tile_id: 't-arch', slot: 0 })],
          pending_count: 0,
          steps: [],
        },
      };
    }
    if (call.path === '/api/tiles' && method === 'POST') {
      if (createStatus !== 200) {
        return {
          status: createStatus,
          body: { error: 'position_taken', message: 'This position is already taken', detail: null },
        };
      }
      const tile = { ...(call.body as object), id: 't-new', deleted_at: null };
      tiles.push(tile as (typeof tiles)[number]);
      return { status: 200, body: tile };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

async function createPayments() {
  render(<App />);
  await screen.findAllByTestId('tile-hex');
  const spot = Array.from(document.querySelectorAll<HTMLElement>('.hex-empty')).find(
    (el) => el.getAttribute('data-q') === '2' && el.getAttribute('data-r') === '-2',
  )!;
  fireEvent.click(within(spot).getByRole('button', { name: /create a new tile here/i }));
  const editor = await screen.findByRole('dialog');
  fireEvent.change(within(editor).getByLabelText(/^title$/i), { target: { value: 'Payments' } });
  fireEvent.change(within(editor).getByLabelText(/^description$/i), {
    target: { value: 'Gateway and fraud checks' },
  });
  fireEvent.click(within(editor).getByRole('button', { name: 'Create the tile' }));
}

describe('Avviso dopo la creazione di una tile', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('dopo la creazione spiega che le pedine esistenti restano dove sono', async () => {
    install();
    await createPayments();
    const notice = await screen.findByRole('dialog', { name: /payments.*is on the board/i });
    expect(notice.getAttribute('aria-modal')).toBe('true');
    expect(within(notice).getByText(/pawns already on the board stay where they are/i)).toBeDefined();
    expect(within(notice).getByText(/drag them onto it/i)).toBeDefined();
    expect(within(notice).getByText(/suggestions to confirm/i)).toBeDefined();
  });

  it('Got it chiude l avviso e la tile resta sulla board', async () => {
    install();
    await createPayments();
    const notice = await screen.findByRole('dialog', { name: /is on the board/i });
    fireEvent.click(within(notice).getByRole('button', { name: 'Got it' }));
    await waitFor(() => expect(screen.queryByRole('dialog', { name: /is on the board/i })).toBeNull());
    expect(document.querySelector('.hex-tile[data-tile-id="t-new"]')).not.toBeNull();
  });

  it('Esc chiude l avviso', async () => {
    install();
    await createPayments();
    await screen.findByRole('dialog', { name: /is on the board/i });
    fireEvent.keyDown(window, { key: 'Escape' });
    await waitFor(() => expect(screen.queryByRole('dialog', { name: /is on the board/i })).toBeNull());
  });

  it('se la creazione fallisce l avviso non compare', async () => {
    install(409);
    await createPayments();
    await screen.findByText(/already taken/i);
    expect(screen.queryByRole('dialog', { name: /is on the board/i })).toBeNull();
  });
});
