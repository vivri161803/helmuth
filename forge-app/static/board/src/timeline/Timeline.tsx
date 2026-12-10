import { useEffect, useMemo, useState, type ChangeEvent } from 'react';
import type { BoardStep } from '../api/client';
import { UI_COLORS } from '../board/sprites/palette';

const STEP_INTERVAL_MS = 500;

type DayBucket = {
  day: string;
  count: number;
  lastStepIndex: number;
};

type PlayState = {
  steps: BoardStep[];
  origin: number;
};

type TimelineProps = {
  steps: BoardStep[];
  stepIndex: number;
  onStepChange: (stepIndex: number) => void;
};

function utcDay(occurredAt: string): string {
  const parsed = new Date(occurredAt);
  if (Number.isNaN(parsed.getTime())) return occurredAt.slice(0, 10);
  return parsed.toISOString().slice(0, 10);
}

function groupByDay(steps: BoardStep[]): DayBucket[] {
  const buckets = new Map<string, DayBucket>();
  steps.forEach((step, index) => {
    const day = utcDay(step.occurred_at);
    const existing = buckets.get(day);
    if (existing) {
      existing.count += 1;
      existing.lastStepIndex = index;
    } else {
      buckets.set(day, { day, count: 1, lastStepIndex: index });
    }
  });
  return Array.from(buckets.values()).sort((a, b) => a.day.localeCompare(b.day));
}

export function Timeline({ steps, stepIndex, onStepChange }: TimelineProps) {
  const [playState, setPlayState] = useState<PlayState | null>(null);
  const lastStepIndex = Math.max(0, steps.length - 1);
  const playOrigin = playState && playState.steps === steps ? playState.origin : null;
  const playing = playOrigin !== null;

  const days = useMemo(() => groupByDay(steps), [steps]);
  const maxDayCount = useMemo(
    () => days.reduce((highest, bucket) => Math.max(highest, bucket.count), 1),
    [days],
  );

  useEffect(() => {
    if (playOrigin === null) return;
    let current = playOrigin;
    const timer = window.setInterval(() => {
      const next = current + 1;
      if (next >= lastStepIndex) {
        current = lastStepIndex;
        onStepChange(lastStepIndex);
        setPlayState(null);
        window.clearInterval(timer);
        return;
      }
      current = next;
      onStepChange(next);
    }, STEP_INTERVAL_MS);
    return () => window.clearInterval(timer);
  }, [playOrigin, lastStepIndex, onStepChange]);

  if (steps.length === 0) return null;

  const currentStep = steps[Math.min(Math.max(stepIndex, 0), lastStepIndex)];
  const activeDay = utcDay(currentStep.occurred_at);
  const isHistorical = stepIndex < lastStepIndex;

  const handleSliderChange = (event: ChangeEvent<HTMLInputElement>) => {
    const next = Number(event.target.value);
    setPlayState(null);
    onStepChange(next);
  };

  const handleTogglePlay = () => {
    if (playing) {
      setPlayState(null);
      return;
    }
    if (lastStepIndex === 0) return;
    const start = stepIndex >= lastStepIndex ? 0 : stepIndex;
    if (start !== stepIndex) {
      onStepChange(start);
    }
    setPlayState({ steps, origin: start });
  };

  const handleDayClick = (targetStep: number) => {
    setPlayState(null);
    onStepChange(targetStep);
  };

  return (
    <section
      aria-label="Timeline"
      style={{
        marginTop: 14,
        padding: '10px 14px',
        background: UI_COLORS.tileSurface,
        border: `1px solid ${UI_COLORS.anthracite}`,
        borderRadius: 4,
        display: 'flex',
        flexDirection: 'column',
        gap: 10,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
        <button
          type="button"
          onClick={handleTogglePlay}
          disabled={lastStepIndex === 0}
          style={{
            background: playing ? UI_COLORS.terracotta : UI_COLORS.anthracite,
            color: '#fff',
            border: `1px solid ${UI_COLORS.anthracite}`,
            cursor: lastStepIndex === 0 ? 'default' : 'pointer',
            padding: '4px 12px',
            fontSize: 12,
            minWidth: 64,
          }}
        >
          {playing ? 'Pause' : 'Play'}
        </button>
        <input
          type="range"
          aria-label="Timeline step"
          min={0}
          max={lastStepIndex}
          step={1}
          value={stepIndex}
          onChange={handleSliderChange}
          style={{ flex: 1 }}
        />
        <span
          style={{
            fontFamily: 'ui-monospace, monospace',
            fontSize: 12,
            whiteSpace: 'nowrap',
            color: isHistorical ? UI_COLORS.terracotta : UI_COLORS.anthracite,
          }}
        >
          {activeDay} · {stepIndex + 1}/{steps.length}
          {isHistorical ? ' · Read-only' : ''}
        </span>
      </div>
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-end',
          gap: 6,
          height: 36,
          paddingTop: 4,
        }}
      >
        {days.map((bucket) => {
          const height = Math.max(4, Math.round((bucket.count / maxDayCount) * 28));
          const isActive = bucket.day === activeDay;
          return (
            <div
              key={bucket.day}
              data-testid="timeline-day"
              data-day={bucket.day}
              data-count={String(bucket.count)}
              title={`${bucket.day}: ${bucket.count} ${bucket.count === 1 ? 'step' : 'steps'}`}
              onClick={() => handleDayClick(bucket.lastStepIndex)}
              style={{
                flex: 1,
                minWidth: 8,
                height,
                background: isActive ? UI_COLORS.terracotta : UI_COLORS.anthracite,
                opacity: isActive ? 1 : 0.45,
                cursor: 'pointer',
                borderRadius: '2px 2px 0 0',
              }}
            />
          );
        })}
      </div>
    </section>
  );
}
