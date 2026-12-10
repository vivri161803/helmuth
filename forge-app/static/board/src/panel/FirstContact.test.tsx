import { cleanup, fireEvent, render, screen, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { install, invokeRemote, makeDecision } from '../board/boardFixture';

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

describe('First contact', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('T10-A4 il pannello mostra la data del primo contatto', async () => {
    install({
      decisions: [makeDecision('d1', { first_contact_at: '2025-02-01T09:00:00Z' })],
    });
    render(<App />);
    const panel = await openPanel('d1');
    expect(within(panel).getByText(/first contact/i).textContent).toContain('2025-02-01');
  });

  it('T10-A4 senza primo contatto il pannello non mostra la riga', async () => {
    install({ decisions: [makeDecision('d1')] });
    render(<App />);
    const panel = await openPanel('d1');
    expect(within(panel).queryByText(/first contact/i)).toBeNull();
  });
});
