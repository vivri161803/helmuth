import { act, cleanup, createEvent, fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { invokeRemote, makeDecision, makeTiles, type Call } from './boardFixture';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

type Tile = Omit<ReturnType<typeof makeTiles>[number], 'q' | 'r'> & { q: number; r: number };

function pointer(target: Element, type: string, x: number, y: number) {
  const ev = createEvent(type, target, { clientX: x, clientY: y, pointerId: 1, bubbles: true });
  Object.defineProperty(ev, 'clientX', { value: x });
  Object.defineProperty(ev, 'clientY', { value: y });
  fireEvent(target, ev);
}

function stepOf(seq: number, type: string, occurred_at: string, tiles: Tile[]) {
  return { seq, type, occurred_at, changed_decisions: [], changed_tiles: tiles };
}

type World = {
  tiles: Tile[];
  steps: ReturnType<typeof stepOf>[];
  moveStatus: number;
};

function newWorld(withHistory = false): World {
  const tiles = makeTiles();
  const steps = [stepOf(1, 'baseline_confirmed', '2026-01-01T00:00:00Z', makeTiles())];
  if (withHistory) {
    const moved = tiles.map((t) => (t.id === 't-arch' ? { ...t, q: -2, r: 1 } : t));
    steps.push(stepOf(2, 'tile_moved', new Date().toISOString(), [moved[0]]));
    return { tiles: moved, steps, moveStatus: 200 };
  }
  return { tiles, steps, moveStatus: 200 };
}

function install(world: World) {
  const decisions = [
    makeDecision('d-1', { tile_id: 't-arch', slot: 0 }),
    makeDecision('d-2', { tile_id: 't-arch', slot: 1 }),
    makeDecision('d-3', { tile_id: 't-api', slot: 0 }),
  ];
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
          tiles: JSON.parse(JSON.stringify(world.tiles)),
          decisions,
          pending_count: 0,
          steps: JSON.parse(JSON.stringify(world.steps)),
        },
      };
    }
    const move = call.path.match(/^\/api\/tiles\/([^/]+)\/move$/);
    if (move && method === 'POST') {
      if (world.moveStatus !== 200) {
        return {
          status: world.moveStatus,
          body: { error: 'validation_error', message: 'Off the plane', detail: null },
        };
      }
      const { q, r } = call.body as { q: number; r: number };
      const mine = world.tiles.find((t) => t.id === move[1])!;
      const other = world.tiles.find((t) => t.q === q && t.r === r && t.id !== mine.id);
      const changed: Tile[] = [];
      if (other) {
        other.q = mine.q;
        other.r = mine.r;
        changed.push(other);
      }
      mine.q = q;
      mine.r = r;
      changed.push(mine);
      const step = stepOf(world.steps.length + 1, 'tile_moved', new Date().toISOString(), changed);
      world.steps.push(step);
      return { status: 200, body: JSON.parse(JSON.stringify(step)) };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function tileCalls(): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => /^\/api\/tiles\/[^/]+\/move$/.test(c.path) && c.method === 'POST');
}

function tileEl(id: string): HTMLElement {
  const found = Array.from(document.querySelectorAll<HTMLElement>('.hex-tile')).find(
    (el) => el.getAttribute('data-tile-id') === id,
  );
  if (!found) throw new Error(`tile ${id} not rendered`);
  return found;
}

function hexOf(id: string): HTMLElement {
  const found = screen
    .getAllByTestId('tile-hex')
    .find((el) => el.getAttribute('data-tile-id') === id);
  if (!found) throw new Error(`hex of ${id} not rendered`);
  return found;
}

function pos(id: string): string {
  const el = tileEl(id);
  return `${el.getAttribute('data-q')},${el.getAttribute('data-r')}`;
}

async function longPress(target: Element) {
  vi.useFakeTimers();
  pointer(target, 'pointerdown', 100, 100);
  await act(async () => {
    vi.advanceTimersByTime(550);
  });
  vi.useRealTimers();
}

async function enterEditMode() {
  await longPress(hexOf('t-arch'));
  await screen.findByTestId('edit-mode-bar');
}

function drag(from: Element, to: Element) {
  pointer(from, 'pointerdown', 100, 100);
  pointer(from, 'pointermove', 160, 140);
  pointer(to, 'pointermove', 200, 160);
  pointer(to, 'pointerup', 200, 160);
}

function freeSpot(): HTMLElement {
  const spots = Array.from(document.querySelectorAll<HTMLElement>('.hex-empty'));
  const spot = spots.find((s) => s.getAttribute('data-q') === '2' && s.getAttribute('data-r') === '-2') ?? spots[0];
  if (!spot) throw new Error('no free hex');
  return spot;
}

async function renderBoard(world: World) {
  install(world);
  render(<App />);
  await screen.findAllByTestId('tile-hex');
}

describe('Moving tiles (T26)', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    vi.useRealTimers();
    cleanup();
  });

  it('T26-A1 without a long press there is no edit mode', async () => {
    await renderBoard(newWorld());
    expect(screen.queryByTestId('edit-mode-bar')).toBeNull();
    document.querySelectorAll('.hex-tile').forEach((el) => {
      expect(el.getAttribute('data-editing')).not.toBe('true');
    });
  });

  it('T26-A1 a long press on a tile opens the bar with Done and makes the tiles wiggle', async () => {
    await renderBoard(newWorld());
    await enterEditMode();
    const bar = screen.getByTestId('edit-mode-bar');
    expect(bar.textContent?.replace(/Done/g, '').trim().length).toBeGreaterThan(0);
    expect(within(bar).getByRole('button', { name: /done/i })).toBeDefined();
    const tiles = Array.from(document.querySelectorAll('.hex-tile'));
    expect(tiles.length).toBeGreaterThan(1);
    tiles.forEach((el) => expect(el.getAttribute('data-editing')).toBe('true'));
  });

  it('T26-A1 a short press does not open the mode', async () => {
    await renderBoard(newWorld());
    vi.useFakeTimers();
    const hex = hexOf('t-arch');
    pointer(hex, 'pointerdown', 100, 100);
    await act(async () => {
      vi.advanceTimersByTime(300);
    });
    pointer(hex, 'pointerup', 100, 100);
    await act(async () => {
      vi.advanceTimersByTime(600);
    });
    vi.useRealTimers();
    expect(screen.queryByTestId('edit-mode-bar')).toBeNull();
  });

  it('T26-A1 moving the pointer more than 8 px cancels the press', async () => {
    await renderBoard(newWorld());
    vi.useFakeTimers();
    const hex = hexOf('t-arch');
    pointer(hex, 'pointerdown', 100, 100);
    pointer(hex, 'pointermove', 120, 100);
    await act(async () => {
      vi.advanceTimersByTime(600);
    });
    vi.useRealTimers();
    expect(screen.queryByTestId('edit-mode-bar')).toBeNull();
  });

  it('T26-A1 Done leaves edit mode', async () => {
    await renderBoard(newWorld());
    await enterEditMode();
    fireEvent.click(within(screen.getByTestId('edit-mode-bar')).getByRole('button', { name: /done/i }));
    await waitFor(() => expect(screen.queryByTestId('edit-mode-bar')).toBeNull());
    document.querySelectorAll('.hex-tile').forEach((el) => {
      expect(el.getAttribute('data-editing')).not.toBe('true');
    });
  });

  it('T26-A2 while dragging a tile the tile has data-dragging', async () => {
    await renderBoard(newWorld());
    await enterEditMode();
    const hex = hexOf('t-arch');
    pointer(hex, 'pointerdown', 100, 100);
    pointer(hex, 'pointermove', 160, 140);
    expect(tileEl('t-arch').getAttribute('data-dragging')).toBe('true');
  });

  it('T26-A2 dropping on a free space calls the backend with that space\'s q and r', async () => {
    const world = newWorld();
    await renderBoard(world);
    await enterEditMode();
    const spot = freeSpot();
    drag(hexOf('t-arch'), spot);
    await waitFor(() => expect(tileCalls()).toHaveLength(1));
    expect(tileCalls()[0].path).toBe('/api/tiles/t-arch/move');
    expect(tileCalls()[0].body).toEqual({
      q: Number(spot.getAttribute('data-q')),
      r: Number(spot.getAttribute('data-r')),
    });
  });

  it('T26-A2 after the move the board reloads and the tile is at the new spot with its pawns', async () => {
    const world = newWorld();
    await renderBoard(world);
    await enterEditMode();
    const spot = freeSpot();
    const q = spot.getAttribute('data-q');
    const r = spot.getAttribute('data-r');
    drag(hexOf('t-arch'), spot);
    await waitFor(() => expect(pos('t-arch')).toBe(`${q},${r}`));
    const pawns = within(tileEl('t-arch')).getAllByTestId('pawn');
    expect(pawns.map((p) => p.getAttribute('data-decision-id')).sort()).toEqual(['d-1', 'd-2']);
  });

  it('T26-A2 after reloading the page the tile is still at the new spot', async () => {
    const world = newWorld();
    await renderBoard(world);
    await enterEditMode();
    const spot = freeSpot();
    const expected = `${spot.getAttribute('data-q')},${spot.getAttribute('data-r')}`;
    drag(hexOf('t-arch'), spot);
    await waitFor(() => expect(tileCalls()).toHaveLength(1));
    cleanup();
    render(<App />);
    await screen.findAllByTestId('tile-hex');
    expect(pos('t-arch')).toBe(expected);
  });

  it('T26-A2 dropping on the same tile does not call the backend', async () => {
    await renderBoard(newWorld());
    await enterEditMode();
    drag(hexOf('t-arch'), hexOf('t-arch'));
    await act(async () => {});
    expect(tileCalls()).toHaveLength(0);
    expect(pos('t-arch')).toBe('0,0');
  });

  it('T26-A2 if the backend rejects the tile stays where it was', async () => {
    const world = newWorld();
    world.moveStatus = 422;
    await renderBoard(world);
    await enterEditMode();
    drag(hexOf('t-arch'), freeSpot());
    await waitFor(() => expect(tileCalls()).toHaveLength(1));
    await act(async () => {});
    expect(pos('t-arch')).toBe('0,0');
  });

  it('T26-A3 dropping on another tile calls the backend with the other tile\'s origin', async () => {
    await renderBoard(newWorld());
    await enterEditMode();
    drag(hexOf('t-arch'), hexOf('t-data'));
    await waitFor(() => expect(tileCalls()).toHaveLength(1));
    expect(tileCalls()[0].path).toBe('/api/tiles/t-arch/move');
    expect(tileCalls()[0].body).toEqual({ q: 1, r: 0 });
  });

  it('T26-A3 after the swap the two tiles have swapped spots and the pawns stay in their tiles', async () => {
    await renderBoard(newWorld());
    await enterEditMode();
    drag(hexOf('t-arch'), hexOf('t-data'));
    await waitFor(() => expect(pos('t-arch')).toBe('1,0'));
    expect(pos('t-data')).toBe('0,0');
    const pawns = within(tileEl('t-arch')).getAllByTestId('pawn');
    expect(pawns.map((p) => p.getAttribute('data-decision-id')).sort()).toEqual(['d-1', 'd-2']);
  });

  it('T26-A3 the timeline shows the swap as a single step', async () => {
    await renderBoard(newWorld());
    const slider = screen.getByRole('slider') as HTMLInputElement;
    const before = Number(slider.max);
    await enterEditMode();
    drag(hexOf('t-arch'), hexOf('t-data'));
    await waitFor(() => expect(Number((screen.getByRole('slider') as HTMLInputElement).max)).toBe(before + 1));
    expect(tileCalls()).toHaveLength(1);
  });

  it('T26-A4 on a past timeline step a long press does not open the mode and tiles stay where they were', async () => {
    const world = newWorld(true);
    await renderBoard(world);
    expect(pos('t-arch')).toBe('-2,1');
    fireEvent.change(screen.getByRole('slider'), { target: { value: '0' } });
    await waitFor(() => expect(pos('t-arch')).toBe('0,0'));
    await longPress(hexOf('t-arch'));
    await act(async () => {});
    expect(screen.queryByTestId('edit-mode-bar')).toBeNull();
    document.querySelectorAll('.hex-tile').forEach((el) => {
      expect(el.getAttribute('data-editing')).not.toBe('true');
    });
    expect(pos('t-arch')).toBe('0,0');
    expect(pos('t-api')).toBe('1,-1');
    expect(tileCalls()).toHaveLength(0);
  });

  it('T26-A4 going back to the last step the tile is where it was moved', async () => {
    const world = newWorld(true);
    await renderBoard(world);
    const last = (screen.getByRole('slider') as HTMLInputElement).max;
    fireEvent.change(screen.getByRole('slider'), { target: { value: '0' } });
    await waitFor(() => expect(pos('t-arch')).toBe('0,0'));
    fireEvent.change(screen.getByRole('slider'), { target: { value: last } });
    await waitFor(() => expect(pos('t-arch')).toBe('-2,1'));
  });
});
