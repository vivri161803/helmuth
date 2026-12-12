import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

const invokeRemote = vi.fn();

vi.mock('@forge/bridge', () => ({
  invokeRemote: (...args: unknown[]) => invokeRemote(...args),
}));

import { DeleteBoard } from './DeleteBoard';

describe('DeleteBoard', () => {
  beforeEach(() => {
    invokeRemote.mockReset();
  });
  afterEach(() => {
    cleanup();
  });

  it('asks for confirmation before calling the API', () => {
    render(<DeleteBoard onDeleted={() => {}} />);
    fireEvent.click(screen.getByRole('button', { name: 'Delete board' }));
    expect(invokeRemote).not.toHaveBeenCalled();
    expect(screen.getByRole('group', { name: 'Delete the board' }).textContent).toMatch(
      /Jira and\s+Confluence stay/,
    );
  });

  it('deletes the board and reports it', async () => {
    invokeRemote.mockResolvedValue({ status: 204, body: undefined });
    const onDeleted = vi.fn();
    render(<DeleteBoard onDeleted={onDeleted} />);
    fireEvent.click(screen.getByRole('button', { name: 'Delete board' }));
    fireEvent.click(screen.getByRole('button', { name: 'Delete permanently' }));
    await waitFor(() => expect(onDeleted).toHaveBeenCalledTimes(1));
    expect(invokeRemote).toHaveBeenCalledWith({ path: '/api/board', method: 'DELETE', body: undefined });
  });

  it('cancel goes back without calling the API', () => {
    render(<DeleteBoard onDeleted={() => {}} />);
    fireEvent.click(screen.getByRole('button', { name: 'Delete board' }));
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));
    expect(screen.getByRole('button', { name: 'Delete board' })).toBeTruthy();
    expect(invokeRemote).not.toHaveBeenCalled();
  });

  it('explains when the user is not a project administrator', async () => {
    invokeRemote.mockResolvedValue({
      status: 403,
      body: { error: 'forbidden', message: 'Only a project administrator can delete the board', detail: null },
    });
    const onDeleted = vi.fn();
    render(<DeleteBoard onDeleted={onDeleted} />);
    fireEvent.click(screen.getByRole('button', { name: 'Delete board' }));
    fireEvent.click(screen.getByRole('button', { name: 'Delete permanently' }));
    expect((await screen.findByRole('alert')).textContent).toMatch(/project administrator/);
    expect(onDeleted).not.toHaveBeenCalled();
  });
});
