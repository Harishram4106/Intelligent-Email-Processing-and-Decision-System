import type { Email, EmailEntities } from '@/types';

interface AIInsightsProps {
  email: Email;
}

function confidenceColor(confidence: number | null) {
  if (confidence === null || confidence === undefined) return 'bg-canvas text-textSecondary';
  if (confidence >= 0.8) return 'bg-success/10 text-success';
  if (confidence >= 0.5) return 'bg-warning/10 text-warning';
  return 'bg-danger/10 text-danger';
}

function entityEntries(entities: EmailEntities | Record<string, unknown> | null) {
  if (!entities) return [];
  return Object.entries(entities).filter(([, value]) => value !== null && value !== undefined && value !== '');
}

export function AIInsights({ email }: AIInsightsProps) {
  const confidencePct = email.confidence !== null && email.confidence !== undefined
    ? Math.round(email.confidence * 100)
    : null;
  const entities = entityEntries(email.entities as EmailEntities | null);

  return (
    <section className="rounded-xl border border-borderLine bg-white p-5 shadow-sm">
      <div className="mb-4 flex items-center justify-between">
        <h3 className="text-sm font-semibold text-textPrimary">AI insights</h3>
        <span className="text-[11px] font-medium uppercase tracking-wide text-textSecondary">Pipeline</span>
      </div>

      <div className="grid grid-cols-2 gap-3 text-sm">
        <div className="rounded-lg border border-borderLine bg-canvas p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-textSecondary">Category</p>
          <p className="mt-1 font-medium text-textPrimary">{email.category || 'Not classified'}</p>
        </div>
        <div className="rounded-lg border border-borderLine bg-canvas p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-textSecondary">Confidence</p>
          <p className="mt-1 inline-flex items-center gap-2 font-medium text-textPrimary">
            {confidencePct !== null ? `${confidencePct}%` : '—'}
            <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${confidenceColor(email.confidence)}`}>
              {confidencePct === null
                ? 'unscored'
                : confidencePct >= 80
                  ? 'high'
                  : confidencePct >= 50
                    ? 'medium'
                    : 'low'}
            </span>
          </p>
        </div>
      </div>

      {entities.length > 0 && (
        <div className="mt-4">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-textSecondary">Entities</p>
          <div className="flex flex-wrap gap-2">
            {entities.map(([key, value]) => (
              <span key={key} className="rounded-full border border-borderLine bg-canvas px-2.5 py-1 text-xs text-textPrimary">
                <span className="text-textSecondary">{key}: </span>
                <span className="font-medium">{String(value)}</span>
              </span>
            ))}
          </div>
        </div>
      )}

      {email.error_message && (
        <p className="mt-3 rounded-lg bg-danger/10 px-3 py-2 text-xs text-danger">
          Last error: {email.error_message}
        </p>
      )}
    </section>
  );
}
