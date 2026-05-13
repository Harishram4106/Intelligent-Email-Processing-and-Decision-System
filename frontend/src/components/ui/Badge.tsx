import type { EmailStatus } from '@/types';

interface BadgeProps {
  status: EmailStatus;
}

const styles: Record<EmailStatus, string> = {
  fetched:      'bg-canvas text-textSecondary',
  processing:   'bg-warning/10 text-warning',
  sending:      'bg-primary/10 text-primary',
  auto_sent:    'bg-success/10 text-success',
  manual_queue: 'bg-orange/10 text-orange',
  failed:       'bg-danger/10 text-danger',
  pending:      'bg-canvas text-textSecondary',
};

const labels: Record<EmailStatus, string> = {
  fetched:      'fetched',
  processing:   'processing',
  sending:      'sending',
  auto_sent:    'auto sent',
  manual_queue: 'needs review',
  failed:       'failed',
  pending:      'pending',
};

export function Badge({ status }: BadgeProps) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-1 text-[11px] font-semibold capitalize ${styles[status] ?? 'bg-canvas text-textSecondary'}`}>
      {labels[status] ?? status}
    </span>
  );
}
