import {
  useInfiniteQuery,
  useQuery,
  useMutation,
  useQueryClient,
  type InfiniteData,
} from '@tanstack/react-query';
import {
  fetchEmails,
  fetchEmail,
  approveEmail,
  rejectEmail,
  retryEmail,
  composeEmail,
  emailKeys,
  type ComposeBody,
} from '@/services/emailService';
import { fetchMetrics, metricsKeys } from '@/services/metricsService';
import { useToast } from '@/context/ToastContext';
import { ApiError } from '@/services/apiClient';
import type { EmailStatus, EmailPage, ApproveRequest } from '@/types';

const EMAIL_PAGE_LIMIT = 30;

export function useEmailsInfinite(status: EmailStatus | '', q = '') {
  return useInfiniteQuery<EmailPage, ApiError, InfiniteData<EmailPage>, readonly unknown[], string | null>({
    queryKey:         emailKeys.list({ status: status || undefined, q: q || undefined }),
    queryFn:          ({ pageParam }) =>
      fetchEmails({
        status: status || undefined,
        q: q || undefined,
        cursor: pageParam ?? undefined,
        limit: EMAIL_PAGE_LIMIT,
      }),
    initialPageParam: null,
    getNextPageParam: (lastPage) => lastPage.next_cursor ?? null,
    refetchInterval:  30_000,
    refetchOnWindowFocus: true,
  });
}

export function useEmail(id: string | null) {
  return useQuery({
    queryKey:  emailKeys.detail(id ?? ''),
    queryFn:   () => fetchEmail(id!),
    enabled:   !!id,
    staleTime: 10_000,
  });
}

export function useMetrics() {
  return useQuery({
    queryKey:        metricsKeys.data(),
    queryFn:         fetchMetrics,
    refetchInterval: 10_000,
    refetchOnWindowFocus: true,
  });
}

function useInvalidateAll(id?: string) {
  const qc = useQueryClient();
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: emailKeys.all }),
      id ? qc.invalidateQueries({ queryKey: emailKeys.detail(id) }) : Promise.resolve(),
      qc.invalidateQueries({ queryKey: metricsKeys.data() }),
    ]);
}

export function useApproveEmail(id: string) {
  const invalidate = useInvalidateAll(id);
  const toast      = useToast();
  return useMutation({
    mutationFn: (body: ApproveRequest) => approveEmail(id, body),
    onSuccess: async (data) => {
      toast.success(data.message || 'Reply sent');
      await invalidate();
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : 'Approve failed');
    },
  });
}

export function useRejectEmail(id: string) {
  const invalidate = useInvalidateAll(id);
  const toast      = useToast();
  return useMutation({
    mutationFn: () => rejectEmail(id),
    onSuccess: async (data) => {
      toast.success(data.message || 'Email rejected');
      await invalidate();
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : 'Reject failed');
    },
  });
}

export function useRetryEmail(id: string) {
  const invalidate = useInvalidateAll(id);
  const toast      = useToast();
  return useMutation({
    mutationFn: () => retryEmail(id),
    onSuccess: async (data) => {
      toast.success(data.message || 'Email re-queued');
      await invalidate();
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : 'Retry failed');
    },
  });
}

export function useComposeEmail() {
  const invalidate = useInvalidateAll();
  const toast      = useToast();
  return useMutation({
    mutationFn: (body: ComposeBody) => composeEmail(body),
    onSuccess: async (data) => {
      toast.success(data.message || 'Email sent');
      await invalidate();
    },
    onError: (err) => {
      toast.error(err instanceof ApiError ? err.message : 'Send failed');
    },
  });
}
