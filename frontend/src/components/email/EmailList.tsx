import { useEffect, useMemo } from 'react';
import { AlertCircle } from 'lucide-react';
import { EmailListItem } from './EmailListItem';
import { EmailListSkeleton } from './EmailListSkeleton';
import { Button } from '@/components/ui/Button';
import { useEmailsInfinite } from '@/hooks/useEmailQueries';
import { useUIStore, type ListTab } from '@/store/useStore';
import type { Email } from '@/types';

const tabs: { id: ListTab; label: string }[] = [
  { id: 'all',    label: 'All Mails' },
  { id: 'unread', label: 'Unread' },
  { id: 'others', label: 'Others' },
];

function applyTab(items: Email[], tab: ListTab) {
  if (tab === 'unread') {
    return items.filter((email) =>
      email.status === 'manual_queue' || email.status === 'processing' || email.status === 'fetched',
    );
  }
  if (tab === 'others') {
    return items.filter((email) => email.status === 'auto_sent' || email.status === 'failed');
  }
  return items;
}

const STATUS_LABEL: Record<string, string> = {
  '':            'Inbox',
  manual_queue:  'Manual Queue',
  auto_sent:     'Auto Sent',
  processing:    'Processing',
  failed:        'Failed',
  fetched:       'Fetched',
  sending:       'Sending',
};

export function EmailList() {
  const selectedEmailId = useUIStore((s) => s.selectedEmailId);
  const selectEmail     = useUIStore((s) => s.selectEmail);
  const filterStatus    = useUIStore((s) => s.filterStatus);
  const searchQuery     = useUIStore((s) => s.searchQuery);
  const listTab         = useUIStore((s) => s.listTab);
  const setListTab      = useUIStore((s) => s.setListTab);

  const {
    data, isLoading, isError, error, refetch, isFetching,
    fetchNextPage, hasNextPage, isFetchingNextPage,
  } = useEmailsInfinite(filterStatus, searchQuery);

  const allItems = useMemo(
    () => data?.pages.flatMap((page) => page.items) ?? [],
    [data],
  );
  const visible = useMemo(() => applyTab(allItems, listTab), [allItems, listTab]);

  useEffect(() => {
    if (!selectedEmailId && visible[0]) selectEmail(visible[0].id);
    if (selectedEmailId && !visible.some((email) => email.id === selectedEmailId) && visible[0]) {
      selectEmail(visible[0].id);
    }
  }, [visible, selectEmail, selectedEmailId]);

  const total = data?.pages[0]?.total ?? visible.length;

  const greeting = (() => {
    const hour = new Date().getHours();
    if (hour < 12) return 'Good Morning';
    if (hour < 18) return 'Good Afternoon';
    return 'Good Evening';
  })();

  return (
    <section className="flex h-full min-w-[380px] max-w-[480px] flex-[0_0_420px] flex-col border-r border-borderLine bg-canvas px-6 py-6">
      <div className="mb-5">
        <h1 className="text-2xl font-semibold text-textPrimary">{greeting}</h1>
        <p className="mt-1 text-sm text-textSecondary">
          {STATUS_LABEL[filterStatus] || 'Inbox'} · {total} {total === 1 ? 'email' : 'emails'}
          {searchQuery && <span className="ml-1 text-textSecondary">· filtered by "{searchQuery}"</span>}
        </p>
      </div>

      <div className="mb-4 flex rounded-xl border border-borderLine bg-white p-1 shadow-sm">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => setListTab(tab.id)}
            className={`flex-1 rounded-lg px-3 py-2 text-sm font-medium transition ${
              listTab === tab.id ? 'bg-primary text-white shadow-sm' : 'text-textSecondary hover:bg-canvas'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto pr-1">
        {isLoading && <EmailListSkeleton />}

        {isError && !isLoading && (
          <div className="rounded-xl border border-danger/20 bg-danger/5 p-5 text-sm text-danger shadow-sm">
            <div className="mb-2 flex items-center gap-2 font-semibold">
              <AlertCircle size={16} /> Unable to load emails
            </div>
            <p className="mb-3 text-textSecondary">{error?.message || 'Backend request failed.'}</p>
            <Button type="button" variant="secondary" size="sm" onClick={() => refetch()}>
              Retry
            </Button>
          </div>
        )}

        {!isLoading && !isError && visible.length === 0 && (
          <div className="rounded-xl border border-borderLine bg-white p-6 text-sm text-textSecondary shadow-sm">
            {searchQuery
              ? `No results match "${searchQuery}".`
              : "No emails yet. Click 'Simulate Email' to start demo."}
          </div>
        )}

        {!isLoading && !isError && visible.length > 0 && (
          <div className="space-y-3">
            {visible.map((email) => (
              <EmailListItem
                key={email.id}
                email={email}
                selected={email.id === selectedEmailId}
                onSelect={selectEmail}
              />
            ))}
            {hasNextPage && (
              <button
                type="button"
                onClick={() => fetchNextPage()}
                disabled={isFetchingNextPage}
                className="w-full rounded-xl border border-borderLine bg-white px-4 py-3 text-sm font-medium text-textSecondary shadow-sm transition hover:bg-canvas disabled:opacity-50"
              >
                {isFetchingNextPage ? 'Loading...' : 'Load more'}
              </button>
            )}
            {isFetching && !isFetchingNextPage && (
              <p className="text-center text-[11px] text-textSecondary">Refreshing...</p>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
