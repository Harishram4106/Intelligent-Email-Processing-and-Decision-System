import { api } from './apiClient';
import type { Email, EmailListParams, EmailPage, ApproveRequest, ActionResponse } from '@/types';

export interface EmailListQuery extends EmailListParams {
  q?: string;
}

export const emailKeys = {
  all:    ['emails']                              as const,
  lists:  ()                                       => [...emailKeys.all, 'list']      as const,
  list:   (p: Partial<EmailListQuery>)             => [...emailKeys.lists(), p]       as const,
  detail: (id: string)                             => [...emailKeys.all, 'detail', id] as const,
};

export async function fetchEmails(params: EmailListQuery = {}): Promise<EmailPage> {
  const qs = new URLSearchParams();
  if (params.status) qs.set('status', params.status);
  if (params.cursor) qs.set('cursor', params.cursor);
  if (params.limit)  qs.set('limit',  String(params.limit));
  if (params.q)      qs.set('q',      params.q);
  const query = qs.toString();
  return api.get<EmailPage>(`/emails${query ? `?${query}` : ''}`);
}

export async function fetchEmail(id: string): Promise<Email> {
  return api.get<Email>(`/emails/${encodeURIComponent(id)}`);
}

export async function approveEmail(id: string, body: ApproveRequest): Promise<ActionResponse> {
  return api.post<ActionResponse>(`/emails/${encodeURIComponent(id)}/approve`, body);
}

export async function rejectEmail(id: string): Promise<ActionResponse> {
  return api.post<ActionResponse>(`/emails/${encodeURIComponent(id)}/reject`);
}

export async function retryEmail(id: string): Promise<ActionResponse> {
  return api.post<ActionResponse>(`/emails/${encodeURIComponent(id)}/retry`);
}

export interface ComposeBody {
  to: string;
  subject: string;
  body: string;
}

export async function composeEmail(body: ComposeBody): Promise<ActionResponse> {
  return api.post<ActionResponse>('/emails/compose', body);
}

export interface SimulateBody {
  subject: string;
  body: string;
  sender: string;
}
