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

  const dayLabel = (day: string) => {
    const parsed = new Date(`${day}T00:00:00Z`);
    if (Number.isNaN(parsed.getTime())) return day;
    return parsed.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' });
  };

  return (
    <section
      aria-label="Timeline"
      style={{
        marginTop: 18,
        paddingTop: 16,
        borderTop: `1px solid ${UI_COLORS.line}`,
        display: 'flex',
        flexDirection: 'column',
        gap: 8,
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
        <button
          type="button"
          className="hm-btn"
          onClick={handleTogglePlay}
          disabled={lastStepIndex === 0}
          aria-label={playing ? 'Pause' : 'Play'}
          style={{
            flex: 'none',
            width: 44,
            height: 44,
            padding: 0,
            borderRadius: '50%',
            border: `1px solid ${playing ? UI_COLORS.terracotta : UI_COLORS.anthracite}`,
            background: playing ? UI_COLORS.terracotta : UI_COLORS.anthracite,
            color: UI_COLORS.tileSurface,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
          }}
        >
          {playing ? (
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <rect x="2" y="1.5" width="3.5" height="11" fill="currentColor" />
              <rect x="8.5" y="1.5" width="3.5" height="11" fill="currentColor" />
            </svg>
          ) : (
            <svg width="14" height="14" viewBox="0 0 14 14" aria-hidden="true">
              <path d="M3 1.5 L12.5 7 L3 12.5 Z" fill="currentColor" />
            </svg>
          )}
        </button>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))`,
              alignItems: 'end',
              height: 40,
            }}
          >
            {days.map((bucket, index) => {
              const height = Math.max(4, Math.round((bucket.count / maxDayCount) * 36));
              const isActive = bucket.day === activeDay;
              const isPast = bucket.day <= activeDay;
              const barColor =
                index === 0
                  ? UI_COLORS.anthracite
                  : isPast
                    ? UI_COLORS.terracotta
                    : '#ddd8ce';
              return (
                <button
                  key={bucket.day}
                  type="button"
                  className="hm-day"
                  data-testid="timeline-day"
                  data-day={bucket.day}
                  data-count={String(bucket.count)}
                  aria-label={`${bucket.day}: ${bucket.count} ${bucket.count === 1 ? 'step' : 'steps'}`}
                  aria-current={isActive ? 'date' : undefined}
                  title={`${bucket.day}: ${bucket.count} ${bucket.count === 1 ? 'step' : 'steps'}`}
                  onClick={() => handleDayClick(bucket.lastStepIndex)}
                  style={{
                    height: 40,
                    padding: 0,
                    border: 0,
                    background: 'transparent',
                    cursor: 'pointer',
                    display: 'flex',
                    alignItems: 'flex-end',
                    justifyContent: 'center',
                  }}
                >
                  <span
                    style={{
                      width: 10,
                      height,
                      background: barColor,
                      outline: isActive ? `1px solid ${UI_COLORS.anthracite}` : undefined,
                      outlineOffset: 1,
                      transition: 'background 0.3s',
                    }}
                  />
                </button>
              );
            })}
          </div>
          <input
            type="range"
            aria-label="Timeline step"
            min={0}
            max={lastStepIndex}
            step={1}
            value={stepIndex}
            onChange={handleSliderChange}
            style={{ display: 'block', width: '100%', margin: '6px 0 0', accentColor: UI_COLORS.anthracite }}
          />
          <div
            className="hm-mono"
            style={{
              display: 'grid',
              gridTemplateColumns: `repeat(${days.length}, minmax(0, 1fr))`,
              marginTop: 4,
            }}
          >
            {days.map((bucket) => (
              <span
                key={bucket.day}
                aria-hidden="true"
                style={{
                  textAlign: 'center',
                  fontSize: 11,
                  color: bucket.day === activeDay ? UI_COLORS.anthracite : UI_COLORS.muted,
                  whiteSpace: 'nowrap',
                  overflow: 'hidden',
                }}
              >
                {dayLabel(bucket.day)}
              </span>
            ))}
          </div>
        </div>
      </div>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: 8,
          fontSize: 12,
          color: UI_COLORS.muted,
        }}
      >
        <span>
          {isHistorical
            ? 'You are looking at the past: go back to today to change the board.'
            : 'You can change the board only today. Go back in time to see how it was.'}
        </span>
        <span
          className="hm-mono"
          style={{
            whiteSpace: 'nowrap',
            color: isHistorical ? UI_COLORS.terracotta : UI_COLORS.anthracite,
          }}
        >
          {activeDay} · {stepIndex + 1}/{steps.length}
          {isHistorical ? ' · Read-only' : ''}
        </span>
      </div>
    </section>
  );
}
