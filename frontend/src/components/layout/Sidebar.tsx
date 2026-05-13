import { Mail, Send, Inbox, AlertTriangle, Clock, FolderOpen, FilePlus, Star, Users, type LucideIcon } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { useMetrics } from '@/hooks/useEmailQueries';
import { useUIStore } from '@/store/useStore';
import type { EmailStatus } from '@/types';

interface NavItem {
  label: string;
  icon: LucideIcon;
  status: EmailStatus | '';
  countKey: 'total_processed' | 'manual_queue_total' | 'auto_sent_total' | 'failed_total' | 'processing_total';
}

const navItems: NavItem[] = [
  { label: 'Inbox',         icon: Inbox,          status: '',             countKey: 'total_processed' },
  { label: 'Manual Queue',  icon: AlertTriangle,  status: 'manual_queue', countKey: 'manual_queue_total' },
  { label: 'Auto Sent',     icon: Send,           status: 'auto_sent',    countKey: 'auto_sent_total' },
  { label: 'Processing',    icon: Clock,          status: 'processing',   countKey: 'processing_total' },
  { label: 'Failed',        icon: Mail,           status: 'failed',       countKey: 'failed_total' },
];

const folders = [
  { label: 'Important', icon: Star },
  { label: 'Team',      icon: Users },
  { label: 'Drafts',    icon: FilePlus },
  { label: 'Archives',  icon: FolderOpen },
];

export function Sidebar() {
  const filterStatus   = useUIStore((s) => s.filterStatus);
  const setFilterStatus = useUIStore((s) => s.setFilterStatus);
  const setComposeOpen = useUIStore((s) => s.setComposeOpen);
  const wsConnected    = useUIStore((s) => s.wsConnected);
  const { data: metrics } = useMetrics();

  const used = metrics?.total_processed ?? 0;
  const cap  = Math.max(used, 200);
  const pct  = Math.min(100, Math.round((used / cap) * 100));

  return (
    <aside className="flex h-screen w-[240px] shrink-0 flex-col border-r border-borderLine bg-sidebar px-4 py-5">
      <div className="mb-5 flex items-center gap-3">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-primary text-lg font-semibold text-white">P</div>
        <div className="min-w-0">
          <p className="truncate text-sm font-semibold text-textPrimary">Pipeline Mail</p>
          <p className="truncate text-xs text-textSecondary">{wsConnected ? 'Live · connected' : 'Offline · polling'}</p>
        </div>
      </div>

      <Button type="button" className="mb-5 w-full" onClick={() => setComposeOpen(true)}>
        <FilePlus size={16} /> Compose email
      </Button>

      <nav className="space-y-1">
        {navItems.map((item) => {
          const active = filterStatus === item.status;
          const count = (metrics?.[item.countKey] as number | undefined) ?? 0;
          const Icon = item.icon;
          return (
            <button
              key={item.label}
              type="button"
              onClick={() => setFilterStatus(item.status)}
              className={`flex w-full items-center justify-between rounded-lg px-3 py-2 text-sm font-medium transition ${
                active
                  ? 'bg-primary/10 text-primary'
                  : 'text-textSecondary hover:bg-canvas hover:text-textPrimary'
              }`}
            >
              <span className="flex items-center gap-2.5">
                <Icon size={16} />
                {item.label}
              </span>
              {metrics && count > 0 && (
                <span className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ${active ? 'bg-primary text-white' : 'bg-canvas text-textSecondary'}`}>
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="mt-7">
        <p className="mb-2 px-3 text-[11px] font-semibold uppercase tracking-wide text-textSecondary">Folders</p>
        <div className="space-y-1">
          {folders.map((folder) => {
            const Icon = folder.icon;
            return (
              <button
                key={folder.label}
                type="button"
                className="flex w-full items-center gap-2.5 rounded-lg px-3 py-2 text-left text-sm text-textSecondary transition hover:bg-canvas hover:text-textPrimary"
              >
                <Icon size={16} />
                {folder.label}
              </button>
            );
          })}
        </div>
      </div>

      <div className="mt-auto rounded-xl border border-borderLine bg-canvas p-4">
        <div className="mb-2 flex justify-between text-xs text-textSecondary">
          <span>Pipeline load</span>
          <span>{pct}%</span>
        </div>
        <div className="h-2 rounded-full bg-borderLine">
          <div className="h-2 rounded-full bg-primary transition-all" style={{ width: `${pct}%` }} />
        </div>
        <p className="mt-2 text-[11px] text-textSecondary">{used} processed</p>
      </div>
    </aside>
  );
}
