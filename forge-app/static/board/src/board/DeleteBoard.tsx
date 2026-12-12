import { useState } from 'react';
import { ApiError, deleteBoard } from '../api/client';

type Props = {
  onDeleted: () => void;
  disabled?: boolean;
};

function describe(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.error === 'forbidden') return 'Only a project administrator can delete the board.';
    if (error.error === 'invalid_state') return 'Wait for the running job to finish, then try again.';
    return error.message;
  }
  return 'Helmuth could not delete the board. Try again.';
}

export function DeleteBoard({ onDeleted, disabled = false }: Props) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function remove() {
    setBusy(true);
    setError(null);
    try {
      await deleteBoard();
      onDeleted();
    } catch (failure) {
      setError(describe(failure));
      setBusy(false);
    }
  }

  if (!confirming) {
    return (
      <button
        type="button"
        className="hm-btn"
        onClick={() => setConfirming(true)}
        disabled={disabled}
      >
        Delete board
      </button>
    );
  }

  return (
    <div role="group" aria-label="Delete the board" className="delete-board">
      <p style={{ margin: 0 }}>
        This deletes the board and all its history in Helmuth. Issues and pages in Jira and
        Confluence stay as they are. The demo project can be loaded once a day.
      </p>
      <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
        <button
          type="button"
          className="hm-btn hm-btn-accent"
          onClick={remove}
          disabled={busy}
        >
          Delete permanently
        </button>
        <button
          type="button"
          className="hm-btn"
          onClick={() => {
            setConfirming(false);
            setError(null);
          }}
          disabled={busy}
        >
          Cancel
        </button>
      </div>
      {error ? <p role="alert" style={{ margin: 0 }}>{error}</p> : null}
    </div>
  );
}
