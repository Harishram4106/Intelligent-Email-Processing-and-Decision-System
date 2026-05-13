import { memo } from 'react';
import { Avatar } from '@/components/ui/Avatar';
import { Badge } from '@/components/ui/Badge';
import type { Email } from '@/types';

interface EmailListItemProps {
  email: Email;
  selected: boolean;
  onSelect: (id: string) => void;
}

function formatTime(value: string) {
  const date = new Date(value);
  const now = new Date();
  const sameDay = date.toDateString() === now.toDateString();
  if (sameDay) return new Intl.DateTimeFormat(undefined, { hour: '2-digit', minute: '2-digit' }).format(date);
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(date);
}

function senderName(raw: string) {
  const match = /^(.*?)\s*<.+?>$/.exec(raw);
  return (match?.[1] || raw).trim();
}

const getBadge = (routing_type: string) => {
  const map: Record<string, { label: string; color: string }> = {
    payment_request: { label: '🔴 Manual', color: 'red' },
    product_query: { label: '🟣 DB Response', color: 'purple' },
    invoice_request: { label: '🟡 Invoice', color: 'goldenrod' },
    general_reply: { label: '🟢 AI Reply', color: 'green' }
  };
  return map[routing_type] || { label: '⚪ Unknown', color: 'gray' };
};

function EmailListItemComponent({ email, selected, onSelect }: EmailListItemProps) {
  const unread = email.status === 'manual_queue' || email.status === 'processing' || email.status === 'fetched';
  const preview = (email.body || '').replace(/\s+/g, ' ').trim();
  const badgeInfo = getBadge(email.routing_type || '');

  return (
    <button
      type="button"
      onClick={() => onSelect(email.id)}
      className={`w-full rounded-xl border p-4 text-left shadow-sm transition-all duration-150 ${
        selected
          ? 'border-primary bg-primary/5'
          : 'border-borderLine bg-white hover:-translate-y-px hover:border-primary/40 hover:bg-canvas'
      }`}
    >
      <div className="flex gap-3">
        <Avatar name={senderName(email.sender)} />
        <div className="min-w-0 flex-1">
          <div className="mb-1 flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className={`truncate text-sm ${unread ? 'font-semibold text-textPrimary' : 'font-medium text-textPrimary'}`}>
                {senderName(email.sender)}
              </p>
              <p className={`truncate text-sm ${unread ? 'font-semibold text-textPrimary' : 'text-textPrimary'}`}>
                {email.subject || '(no subject)'}
              </p>
            </div>
            <span className="shrink-0 text-[11px] text-textSecondary">{formatTime(email.updated_at || email.created_at)}</span>
          </div>
          <p className="mb-3 line-clamp-2 text-sm leading-5 text-textSecondary">{preview || 'No preview available.'}</p>
          <div className="flex gap-2 items-center flex-wrap">
            <Badge status={email.status} />
            <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium`} style={{ color: badgeInfo.color, borderColor: badgeInfo.color, borderWidth: 1 }}>
              {badgeInfo.label}
            </span>
          </div>
        </div>
      </div>
    </button>
  );
}

export const EmailListItem = memo(EmailListItemComponent);

