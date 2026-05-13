import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';

import { ToastProvider }  from '@/context/ToastContext';
import { ErrorBoundary }  from '@/components/ErrorBoundary';
import { MainLayout }     from '@/components/layout/MainLayout';
import { useWebSocket }   from '@/hooks/useWebSocket';

// ─── Query client config ──────────────────────────────────────────────────────

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime:            30_000,
      retry:                2,
      refetchOnWindowFocus: true,   // §13 — stale data on tab focus
    },
    mutations: {
      retry: 0,   // mutations should never auto-retry
    },
  },
});

// ─── Inner — hooks must run inside all providers ──────────────────────────────

function AppInner() {
  useWebSocket();   // single WS connection at root

  return <MainLayout />;
}

// ─── Root ─────────────────────────────────────────────────────────────────────

export default function App() {
  return (
    <ErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ToastProvider>
          <AppInner />
        </ToastProvider>
        <ReactQueryDevtools initialIsOpen={false} />
      </QueryClientProvider>
    </ErrorBoundary>
  );
}
