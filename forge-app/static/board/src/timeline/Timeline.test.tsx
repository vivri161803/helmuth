import { act, cleanup, createEvent, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import type { BoardResponse } from '../api/client';
import { invokeRemote, type Call } from '../board/boardFixture';
import fixture from '../../../../../fixtures/board_steps.json';

vi.mock('@forge/bridge', async () => (await import('../board/boardFixture')).bridgeMock());

import { App } from '../App';

const board = fixture as unknown as BoardResponse;
const LAST = (board.steps ?? []).length - 1;

function installFixture() {
  invokeRemote.mockImplementation(async (call: Call) => {
    const method = call.method ?? 'GET';
    if (call.path.startsWith('/api/board') && method === 'GET') {
      return { status: 200, body: JSON.parse(JSON.stringify(board)) };
    }
    if (/^\/api\/decisions\/[^/]+\/history$/.test(call.path) && method === 'GET') {
      return { status: 200, body: { decision: {}, facts: [], pending: [] } };
    }
    return { status: 404, body: { error: 'not_found', message: 'nope', detail: null } };
  });
}

function pawns(): HTMLElement[] {
  return screen.queryAllByTestId('pawn');
}

function pawnOf(id: string): HTMLElement | undefined {
  return pawns().find((el) => el.getAttribute('data-decision-id') === id);
}

function tileEl(id: string): HTMLElement | undefined {
  return Array.from(document.querySelectorAll<HTMLElement>('.hex-tile')).find(
    (el) => el.getAttribute('data-tile-id') === id,
  );
}

function snapshot(): string[] {
  return pawns()
    .map(
      (el) =>
        `${el.getAttribute('data-decision-id')}|${el.getAttribute('data-state')}|${el.getAttribute('data-tile-id')}|${el.getAttribute('data-slot')}`,
    )
    .sort();
}

function goTo(step: number) {
  fireEvent.change(screen.getByRole('slider'), { target: { value: String(step) } });
}

function isLocked(element: HTMLElement | null | undefined): boolean {
  return !element || (element as HTMLButtonElement).disabled === true;
}

function dataTransfer() {
  const store: Record<string, string> = {};
  return {
    setData: (k: string, v: string) => {
      store[k] = v;
    },
    getData: (k: string) => store[k] ?? '',
    effectAllowed: 'move',
    dropEffect: 'move',
    types: [] as string[],
  };
}

function drag(source: HTMLElement, target: HTMLElement) {
  const transfer = dataTransfer();
  fireEvent.dragStart(source, { dataTransfer: transfer });
  fireEvent(target, Object.assign(createEvent.dragEnter(target), { dataTransfer: transfer }));
  fireEvent(target, Object.assign(createEvent.dragOver(target), { dataTransfer: transfer }));
  fireEvent(target, Object.assign(createEvent.drop(target), { dataTransfer: transfer }));
  fireEvent.dragEnd(source, { dataTransfer: transfer });
}

function writeCalls(): Call[] {
  return invokeRemote.mock.calls
    .map((c) => c[0] as Call)
    .filter((c) => (c.method ?? 'GET') !== 'GET');
}

describe('Timeline', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
    installFixture();
  });
  afterEach(() => {
    vi.useRealTimers();
    cleanup();
  });

  it('T14-A1 lo slider parte sull ultimo passo e copre tutti i passi', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    const slider = screen.getByRole('slider') as HTMLInputElement;
    expect(slider.min).toBe('0');
    expect(slider.max).toBe(String(LAST));
    expect(slider.value).toBe(String(LAST));
  });

  it('T14-A1 le barre per giorno contano i passi di ciascun giorno dal tempo zero', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    const bars = screen.getAllByTestId('timeline-day');
    expect(bars.map((bar) => bar.getAttribute('data-day'))).toEqual([
      '2026-01-01',
      '2026-01-02',
      '2026-01-03',
    ]);
    expect(bars.map((bar) => bar.getAttribute('data-count'))).toEqual(['1', '2', '2']);
  });

  it('T14-A1 portando lo slider al passo 0 la board mostra la tile poi cancellata e non le pedine nate dopo', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    expect(tileEl('t-cache')).toBeUndefined();
    expect(pawnOf('d-queue')).toBeDefined();
    goTo(0);
    await waitFor(() => expect(tileEl('t-cache')).toBeDefined());
    expect(pawnOf('d-queue')).toBeUndefined();
    expect(pawnOf('d-cache')?.getAttribute('data-tile-id')).toBe('t-cache');
    expect(pawnOf('d-db')?.getAttribute('data-state')).toBe('confirmed');
    expect(pawns()).toHaveLength(3);
  });

  it('T14-A1 un passo intermedio mostra lo stato di quel passo', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    goTo(2);
    await waitFor(() => expect(pawnOf('d-queue')).toBeDefined());
    expect(pawnOf('d-db')?.getAttribute('data-state')).toBe('challenged');
    expect(tileEl('t-cache')).toBeDefined();
    expect(pawnOf('d-cache')?.getAttribute('data-tile-id')).toBe('t-cache');
    goTo(1);
    await waitFor(() => expect(pawnOf('d-queue')).toBeUndefined());
  });

  it('T14-A4 tornando all ultimo passo la board coincide con quella di oggi', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    const today = snapshot();
    goTo(0);
    await waitFor(() => expect(snapshot()).not.toEqual(today));
    goTo(LAST);
    await waitFor(() => expect(snapshot()).toEqual(today));
    expect(tileEl('t-cache')).toBeUndefined();
    expect(pawnOf('d-cache')?.getAttribute('data-tile-id')).toBe('t-api');
  });

  it('T14-A2 con lo slider su un passo passato le azioni di modifica sono bloccate', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    const pawn = pawnOf('d-db') as HTMLElement;
    fireEvent.click(pawn);
    await screen.findByLabelText(/move/i);
    expect(isLocked(screen.getByLabelText(/move/i) as HTMLSelectElement)).toBe(false);
    expect(isLocked(screen.getByRole('button', { name: 'Refresh' }))).toBe(false);
    expect(pawnOf('d-db')?.getAttribute('draggable')).toBe('true');

    goTo(1);
    await waitFor(() => expect(pawnOf('d-cache')?.getAttribute('data-tile-id')).toBe('t-cache'));
    expect(isLocked(screen.queryByRole('button', { name: 'Confirm' }))).toBe(true);
    expect(isLocked(screen.queryByRole('button', { name: 'Correct' }))).toBe(true);
    expect(isLocked(screen.queryByLabelText(/move/i) as HTMLSelectElement | null)).toBe(true);
    expect(isLocked(screen.getByRole('button', { name: 'Refresh' }))).toBe(true);
    expect(pawnOf('d-db')?.getAttribute('draggable')).not.toBe('true');
  });

  it('T14-A2 trascinare una pedina su un passo passato non scrive nulla', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    goTo(1);
    await waitFor(() => expect(tileEl('t-cache')).toBeDefined());
    drag(pawnOf('d-rest') as HTMLElement, tileEl('t-arch') as HTMLElement);
    await act(async () => {
      await Promise.resolve();
    });
    expect(writeCalls()).toEqual([]);
    expect(pawnOf('d-rest')?.getAttribute('data-tile-id')).toBe('t-api');
  });

  it('T14-A2 tornando all ultimo passo le azioni tornano disponibili', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    fireEvent.click(pawnOf('d-db') as HTMLElement);
    await screen.findByLabelText(/move/i);
    goTo(0);
    await waitFor(() => expect(isLocked(screen.getByRole('button', { name: 'Refresh' }))).toBe(true));
    goTo(LAST);
    await waitFor(() => expect(isLocked(screen.getByRole('button', { name: 'Refresh' }))).toBe(false));
    expect(isLocked(screen.getByLabelText(/move/i) as HTMLSelectElement)).toBe(false);
    expect(pawnOf('d-db')?.getAttribute('draggable')).toBe('true');
  });

  it('T14-A3 il play avanza di due passi al secondo fino all ultimo e poi si ferma', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    goTo(0);
    await waitFor(() => expect(tileEl('t-cache')).toBeDefined());
    vi.useFakeTimers();
    const slider = screen.getByRole('slider') as HTMLInputElement;
    fireEvent.click(screen.getByRole('button', { name: /^play$/i }));
    expect(screen.getByRole('button', { name: /^pause$/i })).toBeDefined();
    expect(slider.value).toBe('0');
    await act(async () => {
      vi.advanceTimersByTime(499);
    });
    expect(slider.value).toBe('0');
    await act(async () => {
      vi.advanceTimersByTime(1);
    });
    expect(slider.value).toBe('1');
    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(slider.value).toBe('2');
    await act(async () => {
      vi.advanceTimersByTime(5000);
    });
    expect(slider.value).toBe(String(LAST));
    expect(screen.getByRole('button', { name: /^play$/i })).toBeDefined();
  });

  it('T14-A3 la pausa ferma l avanzamento', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    goTo(0);
    vi.useFakeTimers();
    const slider = screen.getByRole('slider') as HTMLInputElement;
    fireEvent.click(screen.getByRole('button', { name: /^play$/i }));
    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(slider.value).toBe('1');
    fireEvent.click(screen.getByRole('button', { name: /^pause$/i }));
    await act(async () => {
      vi.advanceTimersByTime(3000);
    });
    expect(slider.value).toBe('1');
  });

  it('T14-A3 durante il play si animano solo le pedine il cui stato cambia', async () => {
    render(<App />);
    await screen.findAllByTestId('pawn');
    goTo(0);
    await waitFor(() => expect(pawnOf('d-cache')?.getAttribute('data-tile-id')).toBe('t-cache'));
    vi.useFakeTimers();
    fireEvent.click(screen.getByRole('button', { name: /^play$/i }));
    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(pawnOf('d-db')?.getAttribute('data-changed')).toBe('true');
    expect(pawnOf('d-rest')?.getAttribute('data-changed')).not.toBe('true');
    expect(pawnOf('d-cache')?.getAttribute('data-changed')).not.toBe('true');
    await act(async () => {
      vi.advanceTimersByTime(500);
    });
    expect(pawnOf('d-queue')?.getAttribute('data-changed')).toBe('true');
    expect(pawnOf('d-db')?.getAttribute('data-changed')).not.toBe('true');
    expect(pawnOf('d-rest')?.getAttribute('data-changed')).not.toBe('true');
  });
});
