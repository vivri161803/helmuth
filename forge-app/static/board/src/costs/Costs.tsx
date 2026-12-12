import { useState } from 'react';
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
  if (!budget) return null;
  return (
    <div className="costs-info">
      <button type="button" aria-expanded={open} onClick={() => setOpen((value) => !value)}>
        Costs and limits
      </button>
      {open ? (
        <div role="note" style={{ fontSize: 12, display: 'flex', flexDirection: 'column', gap: 4 }}>
          <p style={{ margin: 0 }}>
            Helmuth is free to use: the author pays for the models and the servers.
          </p>
          <p style={{ margin: 0 }}>
            Each site can spend up to {usd(budget.tenant_limit_usd)} USD a day on model calls, and all
            sites together up to {usd(budget.global_limit_usd)} USD a day. The limits reset at
            midnight UTC.
          </p>
          <p style={{ margin: 0 }}>
            Loading a full board costs about {BOARD_LOAD_COST_USD} USD.
          </p>
          <p style={{ margin: 0 }}>
            This site: {usd(budget.tenant_spent_usd)} of {usd(budget.tenant_limit_usd)} USD used today.
          </p>
        </div>
      ) : null}
    </div>
  );
}
