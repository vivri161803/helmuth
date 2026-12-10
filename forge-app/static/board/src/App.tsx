import { useCallback, useEffect, useMemo, useState } from "react";
import { view } from "@forge/bridge";
import {
  ApiError,
  getBoard,
  moveDecision,
  type BoardResponse,
  type Decision,
} from "./api/client";
import { HexBoard } from "./board/HexBoard";
import { UI_COLORS } from "./board/sprites/palette";
import { PawnPanel } from "./panel/PawnPanel";
import { PendingBanner } from "./pending/PendingBanner";
import { BaselineReview } from "./review/BaselineReview";
import { JobProgress } from "./jobs/JobProgress";
import { SetupWizard } from "./setup/SetupWizard";
import { stateAt } from "./state/projection";
import { Timeline } from "./timeline/Timeline";

type PageState =
  | { kind: "loading" }
  | {
      kind: "ready";
      projectKey: string;
      board: BoardResponse;
      linkedDecisionId: string | null;
    }
  | { kind: "error"; message: string };

type ProjectContext = {
  extension?: { project?: { key?: string }; location?: string };
};

function decisionInLocation(location: string | undefined): string | null {
  if (!location) return null;
  try {
    return new URL(location).searchParams.get("decision");
  } catch {
    return null;
  }
}

async function loadPage(): Promise<{
  projectKey: string;
  board: BoardResponse;
  linkedDecisionId: string | null;
}> {
  const context = (await view.getContext()) as ProjectContext;
  const projectKey = context.extension?.project?.key;
  if (!projectKey) throw new Error("Open Helmuth from a Jira project.");
  return {
    projectKey,
    board: await getBoard(projectKey),
    linkedDecisionId: decisionInLocation(context.extension?.location),
  };
}

function describeError(error: unknown): string {
  if (error instanceof ApiError) return error.message;
  if (error instanceof Error) return error.message;
  return "Helmuth could not load the board.";
}

type ActiveBoardViewProps = {
  onReload: () => void;
  projectKey: string;
  board: BoardResponse;
  linkedDecisionId: string | null;
  onBoardUpdated: (board: BoardResponse) => void;
};

type TimelineCursor = {
  board: BoardResponse;
  step: number | null;
  prevStep: number | null;
};

function sameDecisionState(a: Decision, b: Decision): boolean {
  return (
    a.state === b.state &&
    (a.tile_id ?? null) === (b.tile_id ?? null) &&
    (a.slot ?? null) === (b.slot ?? null) &&
    (a.ruin_tile_id ?? null) === (b.ruin_tile_id ?? null) &&
    (a.ruin_slot ?? null) === (b.ruin_slot ?? null) &&
    (a.open_transition_id ?? null) === (b.open_transition_id ?? null) &&
    (a.pending_state ?? null) === (b.pending_state ?? null) &&
    (a.pending_tile_id ?? null) === (b.pending_tile_id ?? null) &&
    a.needs_reassign === b.needs_reassign &&
    a.statement === b.statement &&
    (a.accepted_at ?? null) === (b.accepted_at ?? null) &&
    (a.dismissed_at ?? null) === (b.dismissed_at ?? null)
  );
}

function ActiveBoardView({
  projectKey,
  board,
  linkedDecisionId,
  onBoardUpdated,
  onReload,
}: ActiveBoardViewProps) {
  const [selectedDecisionId, setSelectedDecisionId] = useState<string | null>(
    linkedDecisionId,
  );
  const [moving, setMoving] = useState(false);
  const [moveError, setMoveError] = useState<string | null>(null);
  const [historyVersion, setHistoryVersion] = useState(0);
  const [cursor, setCursor] = useState<TimelineCursor>(() => ({
    board,
    step: null,
    prevStep: null,
  }));

  const steps = useMemo(() => (board.steps ? [...board.steps] : []), [board]);
  const hasSteps = steps.length > 0;
  const lastStepIndex = Math.max(0, steps.length - 1);
  const activeCursor =
    cursor.board === board ? cursor : { board, step: null, prevStep: null };
  const stepIndex =
    !hasSteps ||
    activeCursor.step === null ||
    activeCursor.step >= lastStepIndex
      ? lastStepIndex
      : Math.max(0, activeCursor.step);
  const prevStepIndex =
    hasSteps &&
    activeCursor.prevStep !== null &&
    activeCursor.prevStep >= 0 &&
    activeCursor.prevStep <= lastStepIndex
      ? activeCursor.prevStep
      : null;
  const isReadOnly = hasSteps && stepIndex < lastStepIndex;

  const displayedState = useMemo(
    () => stateAt(board, stepIndex),
    [board, stepIndex],
  );
  const tiles = displayedState.tiles;
  const decisions = displayedState.decisions;

  const changedDecisionIds = useMemo(() => {
    if (!hasSteps || prevStepIndex === null || prevStepIndex === stepIndex) {
      return new Set<string>();
    }
    const previous = stateAt(board, prevStepIndex);
    const previousById = new Map(
      previous.decisions.map((decision) => [decision.id, decision]),
    );
    const changed = new Set<string>();
    for (const decision of decisions) {
      const before = previousById.get(decision.id);
      if (!before || !sameDecisionState(before, decision)) {
        changed.add(decision.id);
      }
    }
    return changed;
  }, [board, decisions, hasSteps, prevStepIndex, stepIndex]);

  const selectedDecision = selectedDecisionId
    ? (decisions.find(
        (decision) =>
          decision.id === selectedDecisionId && !decision.dismissed_at,
      ) ?? null)
    : null;

  const handleStepChange = useCallback(
    (nextStep: number) => {
      setCursor((current) => {
        const base =
          current.board === board
            ? current
            : { board, step: null, prevStep: null };
        const currentIndex =
          base.step === null || base.step >= lastStepIndex
            ? lastStepIndex
            : Math.max(0, base.step);
        const clamped = Math.min(Math.max(nextStep, 0), lastStepIndex);
        if (clamped === currentIndex) return base;
        return {
          board,
          step: clamped === lastStepIndex ? null : clamped,
          prevStep: currentIndex,
        };
      });
    },
    [board, lastStepIndex],
  );

  const handleSelectDecision = useCallback((decision: Decision) => {
    setSelectedDecisionId(decision.id);
    setMoveError(null);
  }, []);

  const handleMoveDecision = useCallback(
    async (decisionId: string, tileId: string | null) => {
      if (isReadOnly) return;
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
    [decisions, isReadOnly, projectKey, onBoardUpdated],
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
        minHeight: "100vh",
        padding: 16,
        boxSizing: "border-box",
        fontFamily: "system-ui, -apple-system, sans-serif",
      }}
    >
      <h1 style={{ marginTop: 0, marginBottom: 12, fontSize: 20 }}>Helmuth</h1>
      <PendingBanner board={board} onReload={onReload} readOnly={isReadOnly} />
      {moveError ? (
        <p role="alert" style={{ color: UI_COLORS.terracotta, marginTop: 0 }}>
          {moveError}
        </p>
      ) : null}
      <div
        style={{
          display: "flex",
          gap: 20,
          alignItems: "flex-start",
          flexWrap: "wrap",
        }}
      >
        <div>
          <HexBoard
            tiles={tiles}
            decisions={decisions}
            selectedDecisionId={selectedDecisionId}
            readOnly={isReadOnly}
            changedDecisionIds={changedDecisionIds}
            onSelectDecision={handleSelectDecision}
            onMoveDecision={handleMoveDecision}
          />
          {hasSteps ? (
            <Timeline
              steps={steps}
              stepIndex={stepIndex}
              onStepChange={handleStepChange}
            />
          ) : null}
        </div>
        {selectedDecision ? (
          <PawnPanel
            key={selectedDecision.id}
            decision={selectedDecision}
            tiles={tiles}
            refreshVersion={historyVersion}
            moving={moving}
            readOnly={isReadOnly}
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
  const [state, setState] = useState<PageState>({ kind: "loading" });

  const refresh = useCallback(() => {
    loadPage()
      .then((loaded) => setState({ kind: "ready", ...loaded }))
      .catch((error: unknown) =>
        setState({ kind: "error", message: describeError(error) }),
      );
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  const handleBoardUpdated = useCallback((updated: BoardResponse) => {
    setState((current) =>
      current.kind === "ready" ? { ...current, board: updated } : current,
    );
  }, []);

  if (state.kind === "loading") return <p>Loading Helmuth…</p>;
  if (state.kind === "error") return <p role="alert">{state.message}</p>;

  const { board, projectKey, linkedDecisionId } = state;
  if (board.status === "none") {
    const job = board.job;
    if (
      job &&
      job.type === "load_demo" &&
      (job.status === "queued" || job.status === "running")
    ) {
      return (
        <main>
          <h1>Helmuth</h1>
          <JobProgress
            job={job}
            onFinished={refresh}
            label="Loading the demo project…"
          />
        </main>
      );
    }
    return (
      <SetupWizard
        projectKey={projectKey}
        onBoardCreated={refresh}
        lastJob={job}
      />
    );
  }
  if (board.status === "other_project") {
    return (
      <p>
        This site's Helmuth board lives in the Jira project{" "}
        {board.board_project_key}. Open Helmuth from that project.
      </p>
    );
  }
  if (board.status === "draft") {
    return <BaselineReview board={board} onReload={refresh} />;
  }
  return (
    <ActiveBoardView
      projectKey={projectKey}
      board={board}
      linkedDecisionId={linkedDecisionId}
      onBoardUpdated={handleBoardUpdated}
      onReload={refresh}
    />
  );
}
