import { EmailList } from '@/components/email/EmailList';
import { EmailViewer } from '@/components/email/EmailViewer';
import { Sidebar } from './Sidebar';
import { TopBar } from './TopBar';
import { ComposeModal } from '@/components/compose/ComposeModal';
import { useUIStore } from '@/store/useStore';

export function MainLayout() {
  const error = useUIStore((s) => s.globalError);

  return (
    <div className="flex h-screen overflow-hidden bg-canvas font-sans text-textPrimary">
      <Sidebar />
      <div className="flex min-w-0 flex-1 flex-col">
        <TopBar />
        {error && (
          <div className="border-b border-danger/20 bg-danger/10 px-6 py-2 text-sm text-danger">{error}</div>
        )}
        <main className="flex min-h-0 flex-1 overflow-hidden">
          <EmailList />
          <EmailViewer />
        </main>
      </div>
      <ComposeModal />
    </div>
  );
}
