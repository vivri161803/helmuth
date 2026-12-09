import { useCallback, useEffect, useState } from 'react';
import { view } from '@forge/bridge';
import { ApiError, getBoard, type BoardResponse } from './api/client';
import { HexBoard } from './board/HexBoard';
import { BaselineReview } from './review/BaselineReview';
import { SetupWizard } from './setup/SetupWizard';

type PageState =
  | { kind: 'loading' }
  | { kind: 'ready'; projectKey: string; board: BoardResponse }
  | { kind: 'error'; message: string };

type ProjectContext = { extension?: { project?: { key?: string } } };

async function loadPage(): Promise<{ projectKey: string; board: BoardResponse }> {
  const context = (await view.getContext()) as ProjectContext;
  const projectKey = context.extension?.project?.key;
  if (!projectKey) throw new Error('Open Helmuth from a Jira project.');
  return { projectKey, board: await getBoard(projectKey) };
}

function describeError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return 'Helmuth could not load the board.';
}

export function App() {
  const [state, setState] = useState<PageState>({ kind: 'loading' });

  const refresh = useCallback(() => {
    loadPage()
      .then((loaded) => setState({ kind: 'ready', ...loaded }))
      .catch((error: unknown) => setState({ kind: 'error', message: describeError(error) }));
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  if (state.kind === 'loading') return <p>Loading Helmuth…</p>;
  if (state.kind === 'error') return <p role="alert">{state.message}</p>;

  const { board, projectKey } = state;
  if (board.status === 'none') {
    return <SetupWizard projectKey={projectKey} onBoardCreated={refresh} />;
  }
  if (board.status === 'other_project') {
    return (
      <p>
        This site's Helmuth board lives in the Jira project {board.board_project_key}. Open
        Helmuth from that project.
      </p>
    );
  }
  if (board.status === 'draft') {
    return <BaselineReview board={board} onReload={refresh} />;
  }
  return (
    <main>
      <h1>Helmuth</h1>
      <HexBoard tiles={board.tiles ?? []} />
    </main>
  );
}
