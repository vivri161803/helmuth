import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { view } from "@forge/bridge";
import {
  ApiError,
  getBoard,
  getHealth,
  moveDecision,
  moveTile,
  createTile,
  deleteTile,
  type BoardResponse,
  type Decision,
  type JobSummary,
  type Tile,
  type TileSpec,
} from "./api/client";
import { BoardGuide } from "./board/BoardGuide";
import { DeleteBoard } from "./board/DeleteBoard";
import { HexBoard } from "./board/HexBoard";
import { isInDrift, LegendPawn } from "./board/Pawn";
import { UI_COLORS } from "./board/sprites/palette";
import { PawnPanel } from "./panel/PawnPanel";
import { PendingBanner } from "./pending/PendingBanner";
import { BaselineReview } from "./review/BaselineReview";
import { JobProgress } from "./jobs/JobProgress";
import { PixelProgress } from "./loading/PixelProgress";
import { SetupWizard } from "./setup/SetupWizard";
import { NewTileNotice } from "./setup/NewTileNotice";
import { TileEditor } from "./setup/TileEditor";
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

type TilePanelState =
  | { mode: "new"; q: number; r: number }
  | { mode: "view"; tileId: string };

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

function BoardSummaryHeader({
  decisions,
  pendingCount,
  isReadOnly,
}: {
  decisions: Decision[];
  pendingCount: number;
  isReadOnly: boolean;
}) {
  const visible = decisions.filter((decision) => !decision.dismissed_at);
  const drift = visible.filter(isInDrift).length;
  const provisional = visible.filter((decision) => Boolean(decision.open_transition_id)).length;
  const toConfirm = isReadOnly ? provisional : Math.max(provisional, pendingCount);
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
          The project map, decision by decision
        </h1>
        <div className="hm-mono" style={{ fontSize: 12, color: UI_COLORS.muted }}>
          {`${visible.length} ${visible.length === 1 ? 'decision' : 'decisions'} · `}
          <span style={{ color: UI_COLORS.terracottaText }}>{`${drift} in drift`}</span>
          {` · ${toConfirm} to confirm`}
        </div>
      </div>
      <ul
        aria-label="Legend"
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          gap: 14,
          margin: '12px 0 0',
          padding: 0,
          listStyle: 'none',
          fontSize: 12,
          color: UI_COLORS.label,
        }}
      >
        {LEGEND.map(({ state, label }) => (
          <li key={state} style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <LegendPawn state={state} />
            <span>{label}</span>
            <span className="hm-mono" style={{ color: UI_COLORS.muted }}>
              {` · ${visible.filter((decision) => decision.state === state).length}`}
            </span>
          </li>
        ))}
        <li style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
          <svg
            width="21"
            height="12"
            viewBox="0 0 7 4"
            aria-hidden="true"
            style={{ shapeRendering: 'crispEdges' }}
          >
            <rect x="1" y="0" width="3" height="1" fill="#c9c6c0" />
            <rect x="0" y="1" width="6" height="1" fill="#c9c6c0" />
            <rect x="1" y="3" width="1" height="1" fill={UI_COLORS.rain} />
            <rect x="4" y="3" width="1" height="1" fill={UI_COLORS.rain} />
          </svg>
          <span>Clouds and rain: how much drift is in the tile</span>
        </li>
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
  const [tilePanel, setTilePanel] = useState<TilePanelState | null>(null);
  const [tileError, setTileError] = useState<string | null>(null);
  const [creatingTile, setCreatingTile] = useState(false);
  const [confirmTileId, setConfirmTileId] = useState<string | null>(null);
  const [reassignJob, setReassignJob] = useState<JobSummary | null>(null);
  const [createdTile, setCreatedTile] = useState<Tile | null>(null);
  const closeCreatedTile = useCallback(() => setCreatedTile(null), []);
  const detailsRef = useRef<HTMLElement>(null);
  const detailsKey = tilePanel
    ? tilePanel.mode === "new"
      ? `new-${tilePanel.q}-${tilePanel.r}`
      : `tile-${tilePanel.tileId}`
    : selectedDecisionId
      ? `pawn-${selectedDecisionId}`
      : null;
  useEffect(() => {
    if (!detailsKey) return;
    detailsRef.current?.scrollIntoView?.({ behavior: "smooth", block: "nearest" });
  }, [detailsKey]);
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
    setTilePanel(null);
    setMoveError(null);
  }, []);

  const handleCreateAt = useCallback((q: number, r: number) => {
    setSelectedDecisionId(null);
    setConfirmTileId(null);
    setTileError(null);
    setTilePanel({ mode: "new", q, r });
  }, []);

  const handleOpenTile = useCallback((tileId: string) => {
    setSelectedDecisionId(null);
    setConfirmTileId(null);
    setTileError(null);
    setTilePanel({ mode: "view", tileId });
  }, []);

  const handleCreateTile = useCallback(
    async (spec: TileSpec) => {
      if (isReadOnly) return;
      setCreatingTile(true);
      setTileError(null);
      try {
        const created = await createTile(spec);
        const refreshed = await getBoard(projectKey);
        onBoardUpdated(refreshed);
        setTilePanel(null);
        setCreatedTile(created);
      } catch (error: unknown) {
        setTileError(describeError(error));
      } finally {
        setCreatingTile(false);
      }
    },
    [isReadOnly, projectKey, onBoardUpdated],
  );

  const handleDeleteTile = useCallback(
    async (tileId: string) => {
      if (isReadOnly) return;
      setConfirmTileId(null);
      setTilePanel(null);
      setMoveError(null);
      try {
        const { job_id: jobId } = await deleteTile(tileId);
        const refreshed = await getBoard(projectKey);
        onBoardUpdated(refreshed);
        if (jobId) {
          setReassignJob({ id: jobId, type: "reassign_tiles", status: "queued", error: null });
        }
      } catch (error: unknown) {
        setMoveError(describeError(error));
      }
    },
    [isReadOnly, projectKey, onBoardUpdated],
  );

  const handleReassignFinished = useCallback(async () => {
    setReassignJob(null);
    try {
      const refreshed = await getBoard(projectKey);
      onBoardUpdated(refreshed);
      setHistoryVersion((version) => version + 1);
    } catch (error: unknown) {
      setMoveError(describeError(error));
    }
  }, [projectKey, onBoardUpdated]);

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

  const handleMoveTile = useCallback(
    async (tileId: string, q: number, r: number) => {
      if (isReadOnly) return;
      setMoving(true);
      setMoveError(null);
      try {
        await moveTile(tileId, q, r);
        const refreshed = await getBoard(projectKey);
        onBoardUpdated(refreshed);
      } catch (error: unknown) {
        setMoveError(describeError(error));
      } finally {
        setMoving(false);
      }
    },
    [isReadOnly, projectKey, onBoardUpdated],
  );

  const handleReviewed = useCallback(async () => {
    const refreshed = await getBoard(projectKey);
    onBoardUpdated(refreshed);
    setHistoryVersion((version) => version + 1);
  }, [projectKey, onBoardUpdated]);

  const currentStep = hasSteps ? steps[stepIndex] : null;
  const shownDay = currentStep ? utcDay(currentStep.occurred_at) : null;
  const specTitle = board.board?.spec_title ?? null;
  const liveTileCount = tiles.filter((tile) => !tile.deleted_at).length;
  const shownTilePanel = isReadOnly ? null : tilePanel;
  const viewedTile =
    shownTilePanel?.mode === "view"
      ? (tiles.find((tile) => tile.id === shownTilePanel.tileId && !tile.deleted_at) ?? null)
      : null;

  return (
    <main
      style={{
        background: UI_COLORS.ivoryBg,
        color: UI_COLORS.anthracite,
        minHeight: '100vh',
        boxSizing: 'border-box',
      }}
    >
      {createdTile ? <NewTileNotice tile={createdTile} onClose={closeCreatedTile} /> : null}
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
            <svg
              width="20"
              height="20"
              viewBox="0 0 20 20"
              aria-hidden="true"
              style={{ shapeRendering: 'crispEdges' }}
            >
              <rect x="2" y="8" width="6" height="6" fill={UI_COLORS.anthracite} />
              <rect x="12" y="8" width="2" height="2" fill={UI_COLORS.anthracite} />
              <rect x="16" y="8" width="2" height="2" fill={UI_COLORS.anthracite} />
              <rect x="12" y="12" width="2" height="2" fill={UI_COLORS.anthracite} />
              <rect x="16" y="12" width="2" height="2" fill={UI_COLORS.anthracite} />
            </svg>
            <span style={{ fontWeight: 600, letterSpacing: '-0.01em' }}>Helmuth</span>
          </div>
          <span style={{ color: UI_COLORS.muted }}>
            Confluence ›{' '}
            <span style={{ color: UI_COLORS.anthracite, fontWeight: 500 }}>
              {specTitle ?? 'Your board'}
            </span>
          </span>
        </div>
        <div className="hm-mono" style={{ fontSize: 12, color: UI_COLORS.muted }}>
          {shownDay ? (
            <>
              As of <span style={{ color: UI_COLORS.anthracite }}>{shownDay}</span>
              {' · '}
            </>
          ) : null}
          {`${liveTileCount} ${liveTileCount === 1 ? 'tile' : 'tiles'}`}
          {isReadOnly ? <span style={{ color: UI_COLORS.terracotta }}> · read-only</span> : null}
        </div>
      </header>
      <div style={{ maxWidth: 1400, margin: '0 auto', padding: '16px 28px 40px' }}>
        <PendingBanner board={board} onReload={onReload} readOnly={isReadOnly} />
        {reassignJob ? (
          <JobProgress
            job={reassignJob}
            label="Reclassifying the pawns of the deleted tile"
            onFinished={handleReassignFinished}
          />
        ) : null}
        {moveError ? (
          <p role="alert" style={{ color: UI_COLORS.terracotta, margin: '8px 0 0' }}>
            {moveError}
          </p>
        ) : null}
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: 20,
            marginTop: 16,
          }}
        >
          <section
            className="hm-card"
            aria-label="Board"
            style={{ minWidth: 0, padding: '20px 22px' }}
          >
            <BoardSummaryHeader
              decisions={decisions}
              pendingCount={board.pending_count ?? 0}
              isReadOnly={isReadOnly}
            />
            <HexBoard
              tiles={tiles}
              decisions={decisions}
              selectedDecisionId={selectedDecisionId}
              readOnly={isReadOnly}
              changedDecisionIds={changedDecisionIds}
              onSelectDecision={handleSelectDecision}
              onMoveDecision={handleMoveDecision}
              onMoveTile={handleMoveTile}
              onCreateTile={handleCreateAt}
              onOpenTile={handleOpenTile}
              confirmingTileId={isReadOnly ? null : confirmTileId}
              onConfirmTileChange={setConfirmTileId}
              onDeleteTile={handleDeleteTile}
            />
            {hasSteps ? (
              <Timeline steps={steps} stepIndex={stepIndex} onStepChange={handleStepChange} />
            ) : null}
          </section>
          <aside ref={detailsRef} style={{ minWidth: 0, scrollMarginBottom: 16 }}>
            {shownTilePanel?.mode === "new" ? (
              <TileEditor
                key={`new-${shownTilePanel.q}-${shownTilePanel.r}`}
                mode="new"
                q={shownTilePanel.q}
                r={shownTilePanel.r}
                busy={creatingTile}
                error={tileError}
                onCreate={handleCreateTile}
                onClose={() => setTilePanel(null)}
              />
            ) : viewedTile ? (
              <TileEditor
                key={`view-${viewedTile.id}`}
                mode="view"
                tile={viewedTile}
                onClose={() => setTilePanel(null)}
                onDelete={() => {
                  setTilePanel(null);
                  setConfirmTileId(viewedTile.id);
                }}
              />
            ) : selectedDecision ? (
              <PawnPanel
                key={selectedDecision.id}
                decision={selectedDecision}
                tiles={tiles}
                refreshVersion={historyVersion}
                moving={moving}
                readOnly={isReadOnly}
                specWritable={board.board?.spec_writable ?? true}
                onMove={handleMoveDecision}
                onReviewed={handleReviewed}
                onClose={() => setSelectedDecisionId(null)}
              />
            ) : (
              <BoardGuide steps={steps} tiles={tiles} />
            )}
          </aside>
        </div>
        <section aria-label="Board settings" style={{ marginTop: 32 }}>
          <DeleteBoard onDeleted={onReload} disabled={isReadOnly} />
        </section>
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
        budget={board.budget}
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
