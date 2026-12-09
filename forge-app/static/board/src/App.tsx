import { useCallback, useEffect, useMemo, useState } from 'react';
import { view } from '@forge/bridge';
import { ApiError, getBoard, moveDecision, type BoardResponse, type Decision } from './api/client';
import { HexBoard } from './board/HexBoard';
import { UI_COLORS } from './board/sprites/palette';
import { PawnPanel } from './panel/PawnPanel';
import { PendingBanner } from './pending/PendingBanner';
import { BaselineReview } from './review/BaselineReview';
import { JobProgress } from './jobs/JobProgress';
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

type ActiveBoardViewProps = {
  onReload: () => void;
  projectKey: string;
  board: BoardResponse;
  onBoardUpdated: (board: BoardResponse) => void;
};

function ActiveBoardView({ projectKey, board, onBoardUpdated, onReload }: ActiveBoardViewProps) {
  const [selectedDecisionId, setSelectedDecisionId] = useState<string | null>(null);
  const [moving, setMoving] = useState(false);
  const [moveError, setMoveError] = useState<string | null>(null);
  const [historyVersion, setHistoryVersion] = useState(0);

  const tiles = board.tiles ?? [];
  const decisions = useMemo(() => board.decisions ?? [], [board.decisions]);
  const selectedDecision = selectedDecisionId
    ? (decisions.find((decision) => decision.id === selectedDecisionId) ?? null)
    : null;

  const handleSelectDecision = useCallback((decision: Decision) => {
    setSelectedDecisionId(decision.id);
    setMoveError(null);
  }, []);

  const handleMoveDecision = useCallback(
    async (decisionId: string, tileId: string | null) => {
      const current = decisions.find((decision) => decision.id === decisionId);
      if (current && (current.tile_id ?? null) === tileId) return;
      setMoving(true);
      setMoveError(null);
      try {
        await moveDecision(decisionId, tileId);
        const refreshed = await getBoard(projectKey);
        onBoardUpdated(refreshed);
        setHistoryVersion((version) => version + 1);
      } catch (error: unknown) {
        setMoveError(describeError(error));
      } finally {
        setMoving(false);
      }
    },
    [decisions, projectKey, onBoardUpdated],
  );

  const handleReviewed = useCallback(async () => {
    const refreshed = await getBoard(projectKey);
    onBoardUpdated(refreshed);
    setHistoryVersion((version) => version + 1);
  }, [projectKey, onBoardUpdated]);

  return (
    <main
      style={{
        background: UI_COLORS.ivoryBg,
        color: UI_COLORS.anthracite,
        minHeight: '100vh',
        padding: 16,
        boxSizing: 'border-box',
        fontFamily: 'system-ui, -apple-system, sans-serif',
      }}
    >
      <h1 style={{ marginTop: 0, marginBottom: 12, fontSize: 20 }}>Helmuth</h1>
      <PendingBanner board={board} onReload={onReload} />
      {moveError ? (
        <p role="alert" style={{ color: UI_COLORS.terracotta, marginTop: 0 }}>
          {moveError}
        </p>
      ) : null}
      <div style={{ display: 'flex', gap: 20, alignItems: 'flex-start', flexWrap: 'wrap' }}>
        <HexBoard
          tiles={tiles}
          decisions={decisions}
          selectedDecisionId={selectedDecisionId}
          onSelectDecision={handleSelectDecision}
          onMoveDecision={handleMoveDecision}
        />
        {selectedDecision ? (
          <PawnPanel
            key={selectedDecision.id}
            decision={selectedDecision}
            tiles={tiles}
            refreshVersion={historyVersion}
            moving={moving}
            onMove={handleMoveDecision}
            onReviewed={handleReviewed}
            onClose={() => setSelectedDecisionId(null)}
          />
        ) : null}
      </div>
    </main>
  );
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

  const handleBoardUpdated = useCallback((updated: BoardResponse) => {
    setState((current) =>
      current.kind === 'ready' ? { kind: 'ready', projectKey: current.projectKey, board: updated } : current,
    );
  }, []);

  if (state.kind === 'loading') return <p>Loading Helmuth…</p>;
  if (state.kind === 'error') return <p role="alert">{state.message}</p>;

  const { board, projectKey } = state;
  if (board.status === 'none') {
    const job = board.job;
    if (job && job.type === 'load_demo' && (job.status === 'queued' || job.status === 'running')) {
      return (
        <main>
          <h1>Helmuth</h1>
          <JobProgress job={job} onFinished={refresh} label="Loading the demo project…" />
        </main>
      );
    }
    return <SetupWizard projectKey={projectKey} onBoardCreated={refresh} lastJob={job} />;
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
    <ActiveBoardView
      projectKey={projectKey}
      board={board}
      onBoardUpdated={handleBoardUpdated}
      onReload={refresh}
    />
  );
}
