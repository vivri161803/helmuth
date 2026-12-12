import { useEffect, useRef, useState } from 'react';
import { ApiError, type BudgetSummary } from '../api/client';

const BOARD_LOAD_COST_USD = '0.11';

function usd(value: number): string {
  return value.toFixed(2);
}

function localTime(iso: string): string {
  return new Date(iso).toLocaleTimeString('en-GB', {
    hour: '2-digit',
    minute: '2-digit',
    hour12: false,
  });
}

type Limit = BudgetSummary['exhausted'];

export function budgetLimitMessage(
  budget: BudgetSummary | null | undefined,
  limit: Limit = budget?.exhausted ?? null,
): string {
  const which =
    limit === 'tenant'
      ? 'This site has used its daily model spending limit.'
      : limit === 'global'
        ? 'All sites together have used the daily model spending limit.'
        : 'The daily model spending limit has been reached.';
  const when = budget
    ? `Model calls start again at midnight UTC (${localTime(budget.resets_at)} your time).`
    : 'Model calls start again at midnight UTC.';
  return `${which} ${when} The work already done is not lost.`;
}

function limitFromError(error: ApiError): Limit {
  const detail = error.detail as { limit?: unknown } | null | undefined;
  return detail?.limit === 'tenant' || detail?.limit === 'global' ? detail.limit : null;
}

export function budgetErrorMessage(
  error: unknown,
  budget: BudgetSummary | null | undefined,
): string | null {
  if (!(error instanceof ApiError) || error.error !== 'budget_exceeded') return null;
  return budgetLimitMessage(budget, limitFromError(error) ?? budget?.exhausted ?? null);
}

export function CostsInfo({ budget }: { budget: BudgetSummary | null | undefined }) {
  const [open, setOpen] = useState(false);
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (rootRef.current && !rootRef.current.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setOpen(false);
    };
    document.addEventListener('pointerdown', onPointer);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('pointerdown', onPointer);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  if (!budget) return null;
  const used = budget.tenant_limit_usd > 0 ? budget.tenant_spent_usd / budget.tenant_limit_usd : 0;
  const percent = Math.min(100, Math.max(0, Math.round(used * 100)));

  return (
    <div className="costs-info" ref={rootRef}>
      <button
        type="button"
        className="costs-trigger"
        aria-expanded={open}
        aria-haspopup="dialog"
        onClick={() => setOpen((value) => !value)}
      >
        <span>Costs</span>
        <span className="costs-meter" aria-hidden="true">
          <span style={{ width: `${percent}%` }} />
        </span>
        <span className="hm-mono costs-trigger-amount">
          {usd(budget.tenant_spent_usd)}/{usd(budget.tenant_limit_usd)} USD
        </span>
      </button>
      {open ? (
        <div role="dialog" aria-label="Costs and limits" className="costs-popover">
          <div className="hm-eyebrow">Costs and limits</div>
          <p className="costs-lead">
            Helmuth is free to use: the author pays for the models and the servers.
          </p>
          <div className="costs-today">
            <span className="costs-meter costs-meter-wide" aria-hidden="true">
              <span style={{ width: `${percent}%` }} />
            </span>
            <span>
              This site: {usd(budget.tenant_spent_usd)} of {usd(budget.tenant_limit_usd)} USD used today.
            </span>
          </div>
          <dl className="costs-facts">
            <dt>Per site</dt>{' '}
            <dd className="hm-mono">{usd(budget.tenant_limit_usd)} USD a day</dd>{' '}
            <dt>All sites</dt>{' '}
            <dd className="hm-mono">{usd(budget.global_limit_usd)} USD a day</dd>{' '}
            <dt>Full board load</dt>{' '}
            <dd className="hm-mono">about {BOARD_LOAD_COST_USD} USD</dd>
          </dl>
          <p className="costs-note">The limits cover model calls and reset at midnight UTC.</p>
        </div>
      ) : null}
    </div>
  );
}
