import { api } from './apiClient';
import type { Metrics } from '@/types';

export const metricsKeys = {
  all:  ['metrics']                as const,
  data: () => ['metrics', 'data'] as const,
};

export async function fetchMetrics(): Promise<Metrics> {
  return api.get<Metrics>('/metrics');
}
