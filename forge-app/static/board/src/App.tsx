import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { view } from "@forge/bridge";
import {
  ApiError,
  getBoard,
  getHealth,
  moveDecision,
  type BoardResponse,
  type Decision,
} from "./api/client";
import { HexBoard } from "./board/HexBoard";
import { isInDrift } from "./board/Pawn";
import { UI_COLORS } from "./board/sprites/palette";
import { PawnPanel } from "./panel/PawnPanel";
import { PendingBanner } from "./pending/PendingBanner";
import { BaselineReview } from "./review/BaselineReview";
import { JobProgress } from "./jobs/JobProgress";
import { PixelProgress } from "./loading/PixelProgress";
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

type LoadingPhase = 1 | 2 | 3;

const PHASE_LABELS: Record<LoadingPhase, string> = {
  1: "Connecting to Jira",
  2: "Reaching the backend",
  3: "Reading the board",
};

const SLOW_BACKEND_LABEL = "Still waking the backend…";
const SLOW_BACKEND_MS = 2000;

async function wakeBackend(): Promise<void> {
  try {
    await getHealth();
  } catch {
    return;
  }
}

type BoardResult = { ok: true; board: BoardResponse } | { ok: false; error: unknown };

async function loadPage(onPhase: ((phase: LoadingPhase) => void) | null): Promise<{
  projectKey: string;
  board: BoardResponse;
  linkedDecisionId: string | null;
}> {
  onPhase?.(1);
  const context = (await view.getContext()) as ProjectContext;
  const projectKey = context.extension?.project?.key;
  if (!projectKey) throw new Error("Open Helmuth from a Jira project.");
  const pending: Promise<BoardResult> = getBoard(projectKey).then(
    (board) => ({ ok: true, board }),
    (error: unknown) => ({ ok: false, error }),
  );
  if (onPhase) {
    onPhase(2);
    await wakeBackend();
    onPhase(3);
  }
  const result = await pending;
  if (!result.ok) throw result.error;
  return {
    projectKey,
    board: result.board,
    linkedDecisionId: decisionInLocation(context.extension?.location),
  };
}

function PageLoading({ phase }: { phase: LoadingPhase }) {
  const [slowSince, setSlowSince] = useState<LoadingPhase | null>(null);

  useEffect(() => {
    if (phase !== 2) return;
    const timer = window.setTimeout(() => setSlowSince(2), SLOW_BACKEND_MS);
    return () => window.clearTimeout(timer);
  }, [phase]);

  const label =
    phase === 2 && slowSince === 2 ? SLOW_BACKEND_LABEL : PHASE_LABELS[phase];

  return (
    <main
      className="page-loading"
      style={{
        minHeight: "100vh",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: 28,
        boxSizing: "border-box",
      }}
    >
      <PixelProgress label={label} phase={{ current: phase, total: 3 }} />
    </main>
  );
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

function utcDay(occurredAt: string): string {
  const parsed = new Date(occurredAt);
  if (Number.isNaN(parsed.getTime())) return occurredAt.slice(0, 10);
  return parsed.toISOString().slice(0, 10);
}

type LegendState = Decision['state'];

const LEGEND: { state: LegendState; label: string }[] = [
  { state: 'confirmed', label: 'Confirmed' },
  { state: 'challenged', label: 'Under discussion' },
  { state: 'superseded', label: 'Superseded' },
  { state: 'abandoned', label: 'Abandoned' },
  { state: 'new', label: 'New' },
];

function LegendMark({ state }: { state: LegendState }) {
  const dot = { display: 'inline-block', borderRadius: '50%', boxSizing: 'border-box' } as const;
  if (state === 'confirmed') {
    return <span style={{ ...dot, width: 10, height: 10, background: UI_COLORS.anthracite }} />;
  }
  if (state === 'challenged') {
    return (
      <span
        style={{ ...dot, width: 10, height: 10, border: `2px dashed ${UI_COLORS.terracotta}` }}
      />
    );
  }
  if (state === 'superseded') {
    return (
      <span
        style={{
          ...dot,
          width: 10,
          height: 10,
          background: UI_COLORS.terracotta,
          outline: `1px solid ${UI_COLORS.terracotta}`,
          outlineOffset: 1,
        }}
      />
    );
  }
  if (state === 'abandoned') {
    return (
      <span
        style={{
          ...dot,
          position: 'relative',
          width: 10,
          height: 10,
          border: `1.5px solid ${UI_COLORS.ruinMid}`,
        }}
      >
        <span
          style={{
            position: 'absolute',
            left: -2,
            top: 3,
            width: 12,
            height: 1.5,
            background: UI_COLORS.ruinMid,
            transform: 'rotate(-45deg)',
          }}
        />
      </span>
    );
  }
  return (
    <span
      style={{
        ...dot,
        width: 10,
        height: 10,
        background: UI_COLORS.terracotta,
        boxShadow: `0 0 0 3px ${UI_COLORS.terracottaSoft}`,
      }}
    />
  );
}

function BoardSummaryHeader({ decisions }: { decisions: Decision[] }) {
  const visible = decisions.filter((decision) => !decision.dismissed_at);
  const drift = visible.filter(isInDrift).length;
  return (
    <div>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'baseline',
          gap: 10,
        }}
      >
        <h1 style={{ margin: 0, fontSize: 20, fontWeight: 600, letterSpacing: '-0.01em' }}>
          Where the spec drifted from the work
        </h1>
        <div className="hm-mono" style={{ fontSize: 12, color: UI_COLORS.muted }}>
          {`${visible.length} decisions · `}
          <span style={{ color: UI_COLORS.terracotta }}>{`${drift} in drift`}</span>
        </div>
      </div>
      <ul
        aria-label="Legend"
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: 16,
          margin: '12px 0 0',
          padding: 0,
          listStyle: 'none',
          fontSize: 12,
          color: UI_COLORS.muted,
        }}
      >
        {LEGEND.map(({ state, label }) => (
          <li key={state} style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <LegendMark state={state} />
            <span>{label}</span>
            <span className="hm-mono">
              {` · ${visible.filter((decision) => decision.state === state).length}`}
            </span>
          </li>
        ))}
      </ul>
    </div>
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

  const currentStep = hasSteps ? steps[stepIndex] : null;
  const shownDay = currentStep ? utcDay(currentStep.occurred_at) : null;
  const specTitle = board.board?.spec_title ?? null;

  return (
    <main
      style={{
        background: UI_COLORS.ivoryBg,
        color: UI_COLORS.anthracite,
        minHeight: '100vh',
        boxSizing: 'border-box',
      }}
    >
      <header
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          padding: '14px 28px',
          borderBottom: `1px solid ${UI_COLORS.line}`,
          background: UI_COLORS.tileSurface,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: 14, flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
              <circle cx="6" cy="10" r="3.2" fill={UI_COLORS.anthracite} />
              <circle
                cx="14"
                cy="10"
                r="3.2"
                fill="none"
                stroke={UI_COLORS.anthracite}
                strokeWidth="1.2"
                strokeDasharray="2 2"
              />
            </svg>
            <span style={{ fontWeight: 600, letterSpacing: '-0.01em' }}>Helmuth</span>
          </div>
          <span style={{ color: UI_COLORS.muted }}>
            Confluence ›{' '}
            <span style={{ color: UI_COLORS.anthracite, fontWeight: 500 }}>
              {specTitle ?? 'Specification'}
            </span>
          </span>
        </div>
        {shownDay ? (
          <div className="hm-mono" style={{ fontSize: 12, color: UI_COLORS.muted }}>
            As of <span style={{ color: UI_COLORS.anthracite }}>{shownDay}</span>
            {isReadOnly ? <span style={{ color: UI_COLORS.terracotta }}> · read-only</span> : null}
          </div>
        ) : null}
      </header>
      <div style={{ maxWidth: 1400, margin: '0 auto', padding: '16px 28px 40px' }}>
        <PendingBanner board={board} onReload={onReload} readOnly={isReadOnly} />
        {moveError ? (
          <p role="alert" style={{ color: UI_COLORS.terracotta, margin: '8px 0 0' }}>
            {moveError}
          </p>
        ) : null}
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            gap: 20,
            alignItems: 'flex-start',
            marginTop: 16,
          }}
        >
          <section
            className="hm-card"
            aria-label="Board"
            style={{ flex: '999 1 640px', minWidth: 0, padding: '20px 22px' }}
          >
            <BoardSummaryHeader decisions={decisions} />
            <div style={{ overflowX: 'auto', marginTop: 12 }}>
              <HexBoard
                tiles={tiles}
                decisions={decisions}
                selectedDecisionId={selectedDecisionId}
                readOnly={isReadOnly}
                changedDecisionIds={changedDecisionIds}
                onSelectDecision={handleSelectDecision}
                onMoveDecision={handleMoveDecision}
              />
            </div>
            {hasSteps ? (
              <Timeline steps={steps} stepIndex={stepIndex} onStepChange={handleStepChange} />
            ) : null}
          </section>
          <div style={{ flex: '1 1 340px', minWidth: 0, maxWidth: 440 }}>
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
            ) : (
              <div className="hm-card" style={{ padding: '20px 22px', color: UI_COLORS.muted }}>
                <div className="hm-eyebrow">Decision</div>
                <p style={{ margin: '10px 0 0' }}>
                  Select a pawn to see what the spec says, what the work does today and how it got
                  there.
                </p>
              </div>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}

export function App() {
  const [state, setState] = useState<PageState>({ kind: "loading" });
  const [phase, setPhase] = useState<LoadingPhase>(1);
  const firstLoad = useRef(true);

  const refresh = useCallback(() => {
    const reportPhase = firstLoad.current ? setPhase : null;
    firstLoad.current = false;
    loadPage(reportPhase)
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

  if (state.kind === "loading") return <PageLoading phase={phase} />;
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
        <main className="demo-loading">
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
