import { Avatar } from '@/components/ui/Avatar';
import type { Email } from '@/types';

interface EmailHeaderProps {
  email: Email;
}

function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  }).format(new Date(value));
}

function parseSender(raw: string) {
  const match = /^(.*?)\s*<(.+?)>$/.exec(raw);
  if (match) return { name: match[1].trim() || match[2], email: match[2] };
  return { name: raw, email: raw };
}

export function EmailHeader({ email }: EmailHeaderProps) {
  const { name, email: address } = parseSender(email.sender);

  return (
    <header className="rounded-xl border border-borderLine bg-white p-6 shadow-sm">
      <div className="mb-6 flex items-start justify-between gap-6">
        <h1 className="text-2xl font-semibold leading-8 text-textPrimary">{email.subject || '(no subject)'}</h1>
        <span className="shrink-0 text-sm text-textSecondary">{formatDate(email.updated_at || email.created_at)}</span>
      </div>
      <div className="flex items-center gap-3">
        <Avatar name={name} size="lg" />
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-textPrimary">{name}</p>
          <p className="truncate text-sm text-textSecondary">{address}</p>
        </div>
      </div>
    </header>
  );
}
