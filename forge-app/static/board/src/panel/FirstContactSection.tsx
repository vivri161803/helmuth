import type { DecisionHistoryResponse } from '../api/client';
import { UI_COLORS } from '../board/sprites/palette';
import { SourceLink } from './SourceLink';

type FirstContactDetail = NonNullable<DecisionHistoryResponse['first_contact']>;

type FirstContactSectionProps = {
  date: string;
  detail: FirstContactDetail | null;
  frame: string;
};

const ISSUE_LINK_EXPLANATIONS: Record<string, string> = {
  classifier: 'Link proposed by the classifier.',
  attached: 'Link from evidence attached to the decision.',
};

function isoDay(value: string): string {
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return value.slice(0, 10);
  return parsed.toISOString().slice(0, 10);
}

function gapText(detail: FirstContactDetail): string | null {
  if (detail.born_in_work) return 'Born in the work, without going through the spec';
  const days = detail.days_after_spec;
  if (days === null || days === undefined) return null;
  if (days === 0) return 'the same day as the spec';
  const count = Math.abs(days);
  const unit = count === 1 ? 'day' : 'days';
  return `${count} ${unit} ${days < 0 ? 'before' : 'after'} the spec`;
}

function PathStep({ label, how, color }: { label: string; how: string; color: string }) {
  return (
    <li
      style={{
        display: 'grid',
        gridTemplateColumns: '14px minmax(0, 1fr)',
        gap: 10,
        padding: '8px 0',
        borderTop: '2px solid #ece8e0',
      }}
    >
      <span aria-hidden="true" style={{ width: 8, height: 8, marginTop: 5, background: color }} />
      <div>
        <div style={{ fontSize: 13, fontWeight: 600 }}>{label}</div>
        <div style={{ marginTop: 2, fontSize: 12, color: UI_COLORS.label }}>{how}</div>
      </div>
    </li>
  );
}

export function FirstContactSection({ date, detail, frame }: FirstContactSectionProps) {
  const day = isoDay(detail?.date ?? date);
  const gap = detail ? gapText(detail) : null;
  const isPullRequest = detail?.kind === 'pull_request';
  const issueKey = detail?.issue?.key ?? null;

  return (
    <section
      aria-label="First contact"
      style={{ border: `2px solid ${frame}`, background: UI_COLORS.tileSurface }}
    >
      <div
        className="hm-mono"
        style={{
          padding: '8px 12px',
          background: frame,
          color: UI_COLORS.tileSurface,
          fontSize: 12,
          letterSpacing: '0.04em',
        }}
      >
        {`First contact: ${isoDay(date)}`}
      </div>
      {detail ? (
        <div style={{ padding: '12px 14px', display: 'flex', flexDirection: 'column', gap: 10 }}>
          <div style={{ fontSize: 12, color: UI_COLORS.label }}>The decision meets the code</div>
          {gap ? <div style={{ fontSize: 13, color: '#3e3b36' }}>{gap}</div> : null}
          <div className="hm-eyebrow">
            {isPullRequest ? 'First pull request that touches it' : 'First commit that touches it'}
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'baseline', flexWrap: 'wrap' }}>
            {detail.url ? (
              <SourceLink className="hm-chip" url={detail.url}>
                {detail.ref}
              </SourceLink>
            ) : (
              <span className="hm-chip">{detail.ref}</span>
            )}
            {detail.title ? (
              <span style={{ fontSize: 15, fontWeight: 500 }}>{detail.title}</span>
            ) : null}
          </div>
          <div className="hm-eyebrow">How we got there</div>
          <ol style={{ margin: 0, padding: 0, listStyle: 'none' }}>
            <PathStep
              label={issueKey ? `Decision → Jira ${issueKey}` : 'Decision → Jira'}
              how={ISSUE_LINK_EXPLANATIONS[detail.issue_link ?? 'classifier']}
              color="#2f6fb0"
            />
            <PathStep
              label={issueKey ? `Jira ${issueKey} → ${detail.ref}` : `Jira → ${detail.ref}`}
              how="Link found in the Teamwork Graph between issue, pull request and commit."
              color="#205081"
            />
            <PathStep
              label={`Date: ${day}`}
              how="The oldest among linked pull requests and commits, read from the Bitbucket API."
              color={UI_COLORS.muted}
            />
          </ol>
        </div>
      ) : null}
    </section>
  );
}
