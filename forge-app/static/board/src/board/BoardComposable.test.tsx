import { act, cleanup, createEvent, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { install, invokeRemote, makeDecision, makeTiles, type Call } from './boardFixture';

vi.mock('@forge/bridge', async () => (await import('./boardFixture')).bridgeMock());

import { App } from '../App';

type D = ReturnType<typeof makeDecision>;

function many(tileId: string, n: number, extra: Record<string, unknown> = {}): D[] {
  return Array.from({ length: n }, (_, i) =>
    makeDecision(`${tileId}-${i}`, { tile_id: tileId, slot: i, ...extra }),
  );
}

function hexes(): HTMLElement[] {
  return screen.getAllByTestId('tile-hex');
}

function tileEl(id: string): HTMLElement {
  const found = Array.from(document.querySelectorAll<HTMLElement>('.hex-tile')).find(
    (el) => el.getAttribute('data-tile-id') === id,
  );
  if (!found) throw new Error(`tile ${id} not rendered`);
  return found;
}

function world(): HTMLElement {
  return screen.getByTestId('board-world');
}

function view() {
  const w = world();
  return {
    x: parseFloat(w.getAttribute('data-x') ?? 'NaN'),
    y: parseFloat(w.getAttribute('data-y') ?? 'NaN'),
    zoom: parseFloat(w.getAttribute('data-zoom') ?? 'NaN'),
  };
}

function pointer(target: Element, type: string, x: number, y: number) {
  const ev = createEvent(type, target, { clientX: x, clientY: y, pointerId: 1, bubbles: true });
  Object.defineProperty(ev, 'clientX', { value: x });
  Object.defineProperty(ev, 'clientY', { value: y });
  fireEvent(target, ev);
}

function todayIso(): string {
  return new Date().toISOString();
}

function installWithSteps(decisions: D[], steps: unknown[]) {
  invokeRemote.mockImplementation(async (call: Call) => {
    if (call.path.startsWith('/api/board') && (call.method ?? 'GET') === 'GET') {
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
          tiles: makeTiles(),
          decisions,
          pending_count: 0,
          steps,
        },
      };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function stepsOf(decisions: D[], todayTypes: string[]) {
  const base = {
    seq: 1,
    type: 'baseline_confirmed',
    occurred_at: '2026-01-01T00:00:00Z',
    changed_decisions: decisions,
    changed_tiles: makeTiles(),
  };
  const today = todayTypes.map((type, i) => ({
    seq: i + 2,
    type,
    occurred_at: todayIso(),
    changed_decisions: [],
    changed_tiles: [],
  }));
  return [base, ...today];
}

describe('Board componibile (T24)', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T24-A1 a tile with 12 decisions takes three hexagons', async () => {
    install({ decisions: many('t-arch', 12) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const own = hexes().filter((h) => h.getAttribute('data-tile-id') === 't-arch');
    expect(own.length).toBe(3);
  });

  it('T24-A1 a tile with 5 decisions or fewer takes a single hexagon', async () => {
    install({ decisions: [...many('t-arch', 5), makeDecision('x', { tile_id: 't-api', slot: 0 })] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    for (const id of ['t-arch', 't-api', 't-data']) {
      expect(hexes().filter((h) => h.getAttribute('data-tile-id') === id).length).toBe(1);
    }
  });

  it('T24-A1 no hexagon shows more than 5 pawns and none overlap', async () => {
    install({ decisions: [...many('t-arch', 14), ...many('t-api', 7)] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const counts = new Map<string, number>();
    const spots = new Set<string>();
    for (const p of screen.getAllByTestId('pawn')) {
      const q = p.getAttribute('data-q');
      const r = p.getAttribute('data-r');
      expect(q).not.toBeNull();
      expect(r).not.toBeNull();
      const hexKey = `${q},${r}`;
      counts.set(hexKey, (counts.get(hexKey) ?? 0) + 1);
      const slot = Number(p.getAttribute('data-slot'));
      const spot = `${hexKey}:${slot % 5}`;
      expect(spots.has(spot)).toBe(false);
      spots.add(spot);
    }
    for (const n of counts.values()) expect(n).toBeLessThanOrEqual(5);
  });

  it('T24-A1 every pawn sits in a hexagon of its own tile', async () => {
    install({ decisions: many('t-arch', 12) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const own = hexes()
      .filter((h) => h.getAttribute('data-tile-id') === 't-arch')
      .map((h) => `${h.getAttribute('data-q')},${h.getAttribute('data-r')}`);
    for (const p of screen.getAllByTestId('pawn')) {
      expect(own).toContain(`${p.getAttribute('data-q')},${p.getAttribute('data-r')}`);
    }
  });

  it('T24-A1 the pawns of a tile sit inside its hex-tile element', async () => {
    install({ decisions: many('t-arch', 12) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(within(tileEl('t-arch')).getAllByTestId('pawn').length).toBe(12);
  });

  it('T24-A2 with 30 decisions in one tile no hexagon is shared between tiles', async () => {
    install({ decisions: [...many('t-arch', 30), ...many('t-api', 6), ...many('t-data', 6)] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const keys = hexes().map((h) => `${h.getAttribute('data-q')},${h.getAttribute('data-r')}`);
    expect(new Set(keys).size).toBe(keys.length);
    expect(hexes().filter((h) => h.getAttribute('data-tile-id') === 't-arch').length).toBe(6);
    expect(hexes().filter((h) => h.getAttribute('data-tile-id') === 't-api').length).toBe(2);
    expect(hexes().filter((h) => h.getAttribute('data-tile-id') === 't-data').length).toBe(2);
  });

  it('T24-A2 growing writes nothing to the backend', async () => {
    install({ decisions: [...many('t-arch', 30), ...many('t-api', 6)] });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const writes = invokeRemote.mock.calls
      .map((c) => c[0] as Call)
      .filter((c) => (c.method ?? 'GET') !== 'GET');
    expect(writes).toEqual([]);
  });

  it('T24-A3 dragging the background pans the view by the distance moved', async () => {
    install({ decisions: many('t-arch', 3) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const before = view();
    const viewport = screen.getByTestId('board-viewport');
    pointer(viewport, 'pointerdown', 100, 100);
    pointer(viewport, 'pointermove', 140, 125);
    pointer(viewport, 'pointerup', 140, 125);
    const after = view();
    expect(after.x - before.x).toBeCloseTo(40);
    expect(after.y - before.y).toBeCloseTo(25);
    expect(after.zoom).toBeCloseTo(before.zoom);
  });

  it('T24-A3 Zoom in and Zoom out change the scale by a constant factor', async () => {
    install({ decisions: many('t-arch', 3) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const z0 = view().zoom;
    fireEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
    const z1 = view().zoom;
    fireEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
    const z2 = view().zoom;
    expect(z1 / z0).toBeGreaterThan(1);
    expect(z2 / z1).toBeCloseTo(z1 / z0);
    fireEvent.click(screen.getByRole('button', { name: 'Zoom out' }));
    expect(view().zoom).toBeCloseTo(z1);
  });

  it('T24-A3 the scale stays between 0.3 and 2', async () => {
    install({ decisions: many('t-arch', 3) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    for (let i = 0; i < 40; i += 1) fireEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
    expect(view().zoom).toBeLessThanOrEqual(2 + 1e-9);
    expect(view().zoom).toBeGreaterThan(1);
    for (let i = 0; i < 80; i += 1) fireEvent.click(screen.getByRole('button', { name: 'Zoom out' }));
    expect(view().zoom).toBeGreaterThanOrEqual(0.3 - 1e-9);
    expect(view().zoom).toBeLessThan(1);
  });

  it('T24-A3 Fit restores the initial view that frames all the tiles', async () => {
    install({ decisions: many('t-arch', 3) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const initial = view();
    expect(Number.isFinite(initial.x)).toBe(true);
    expect(Number.isFinite(initial.zoom)).toBe(true);
    fireEvent.click(screen.getByRole('button', { name: 'Zoom in' }));
    const viewport = screen.getByTestId('board-viewport');
    pointer(viewport, 'pointerdown', 10, 10);
    pointer(viewport, 'pointermove', 200, 90);
    pointer(viewport, 'pointerup', 200, 90);
    expect(view()).not.toEqual(initial);
    fireEvent.click(screen.getByRole('button', { name: 'Fit' }));
    const fitted = view();
    expect(fitted.x).toBeCloseTo(initial.x);
    expect(fitted.y).toBeCloseTo(initial.y);
    expect(fitted.zoom).toBeCloseTo(initial.zoom);
  });

  it('T24-A3 dragging a pawn does not pan the view', async () => {
    install({ decisions: many('t-arch', 3) });
    render(<App />);
    const pawns = await screen.findAllByTestId('pawn');
    const before = view();
    const store: Record<string, string> = {};
    const dt = {
      setData: (k: string, v: string) => {
        store[k] = v;
      },
      getData: (k: string) => store[k] ?? '',
      effectAllowed: 'move',
      dropEffect: 'move',
      types: [] as string[],
    };
    act(() => {
      fireEvent.dragStart(pawns[0], { dataTransfer: dt });
    });
    pointer(pawns[0], 'pointerdown', 50, 50);
    pointer(pawns[0], 'pointermove', 90, 90);
    pointer(pawns[0], 'pointerup', 90, 90);
    expect(view()).toEqual(before);
  });

  it('T24-A3 empty spaces are free hexagons adjacent to the tiles', async () => {
    install({ decisions: many('t-arch', 3) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const occupied = new Set(hexes().map((h) => `${h.getAttribute('data-q')},${h.getAttribute('data-r')}`));
    const empties = Array.from(document.querySelectorAll('.hex-empty'));
    expect(empties.length).toBeGreaterThan(0);
    const dirs = [
      [1, 0],
      [1, -1],
      [0, -1],
      [-1, 0],
      [-1, 1],
      [0, 1],
    ];
    for (const e of empties) {
      const q = Number(e.getAttribute('data-q'));
      const r = Number(e.getAttribute('data-r'));
      expect(occupied.has(`${q},${r}`)).toBe(false);
      expect(dirs.some(([dq, dr]) => occupied.has(`${q + dq},${r + dr}`))).toBe(true);
    }
  });

  it('T24-A4 every tile has a label with title and drift/total', async () => {
    install({
      decisions: [
        makeDecision('a', { tile_id: 't-data', slot: 0 }),
        makeDecision('b', { tile_id: 't-data', slot: 1, state: 'challenged', accepted_at: null }),
        makeDecision('c', { tile_id: 't-data', slot: 2 }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const tile = tileEl('t-data');
    expect(within(tile).getByText('Data model')).toBeTruthy();
    expect(within(tile).getByText('1/3')).toBeTruthy();
    expect(within(tileEl('t-arch')).getByText('Architecture')).toBeTruthy();
    expect(within(tileEl('t-arch')).getByText('0/0')).toBeTruthy();
  });

  it('T24-A4 the header shows decisions, in drift and to confirm', async () => {
    install({
      decisions: [
        makeDecision('a'),
        makeDecision('b', { slot: 1, state: 'challenged', accepted_at: null }),
        makeDecision('c', { slot: 2, state: 'new', accepted_at: null, open_transition_id: 'tr-1' }),
        makeDecision('d', { slot: 3 }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const text = document.body.textContent ?? '';
    expect(text).toMatch(/4 decisions/);
    expect(text).toMatch(/2 in drift/);
    expect(text).toMatch(/1 to confirm/);
  });

  it('T24-A4 the tile weather follows the share of decisions in drift', async () => {
    install({
      decisions: [
        ...many('t-arch', 4),
        makeDecision('t-api-0', { tile_id: 't-api', slot: 0, state: 'challenged', accepted_at: null }),
        ...Array.from({ length: 4 }, (_, i) =>
          makeDecision(`t-api-${i + 1}`, { tile_id: 't-api', slot: i + 1 }),
        ),
        makeDecision('t-data-0', { tile_id: 't-data', slot: 0, state: 'challenged', accepted_at: null }),
        makeDecision('t-data-1', { tile_id: 't-data', slot: 1 }),
      ],
    });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(tileEl('t-arch').getAttribute('data-weather')).toBe('clear');
    expect(tileEl('t-api').getAttribute('data-weather')).toBe('clouds');
    expect(tileEl('t-data').getAttribute('data-weather')).toBe('rain');
  });

  it('T24-A4 the legend shows the pawns of the five states and the weather', async () => {
    install({ decisions: many('t-arch', 2) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    const legend = screen.getByLabelText('Legend');
    for (const label of ['Confirmed', 'Under discussion', 'Superseded', 'Abandoned', 'New']) {
      expect(within(legend).getByText(label)).toBeTruthy();
    }
    expect(within(legend).getAllByTestId('legend-pawn').length).toBe(5);
    expect(legend.textContent).toMatch(/Clouds and rain/);
  });

  it('T24-A4 with no selection the Your board guide is on the right', async () => {
    install({ decisions: many('t-arch', 2) });
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(screen.getByRole('region', { name: 'Your board' })).toBeTruthy();
  });

  it('T24-A4 the guide lists the changes to today\'s board', async () => {
    const ds = many('t-arch', 2);
    installWithSteps(ds, stepsOf(ds, ['tile_created', 'tile_moved', 'decision_moved', 'decision_created']));
    render(<App />);
    await screen.findAllByTestId('pawn');
    const guide = screen.getByRole('region', { name: 'Your board' });
    expect(within(guide).getByText('Board changes')).toBeTruthy();
    expect(within(guide).getAllByRole('listitem').length).toBe(3);
  });

  it('T24-A4 without steps today the Board changes list does not appear', async () => {
    const ds = many('t-arch', 2);
    installWithSteps(ds, stepsOf(ds, []));
    render(<App />);
    await screen.findAllByTestId('pawn');
    const guide = screen.getByRole('region', { name: 'Your board' });
    expect(within(guide).queryByText('Board changes')).toBeNull();
  });

  it('T24-A4 the timeline says you can only edit today on the last step', async () => {
    const ds = many('t-arch', 2);
    installWithSteps(ds, stepsOf(ds, ['tile_moved']));
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(
      screen.getByText('You can change the board only today. Go back in time to see how it was.'),
    ).toBeTruthy();
  });

  it('T24-A4 the timeline warns that you are looking at the past on a past step', async () => {
    const ds = many('t-arch', 2);
    installWithSteps(ds, stepsOf(ds, ['tile_moved']));
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.change(screen.getByRole('slider'), { target: { value: '0' } });
    expect(
      screen.getByText('You are looking at the past: go back to today to change the board.'),
    ).toBeTruthy();
  });
});
