// ─── Email ────────────────────────────────────────────────────────────────────

export type EmailStatus =
  | 'fetched'
  | 'pending'
  | 'processing'
  | 'sending'
  | 'auto_sent'
  | 'manual_queue'
  | 'failed';

export type EmailCategory =
  | 'Order Status'
  | 'Payment / Invoice'
  | 'Delivery Delay'
  | 'Complaint'
  | 'Product/Price Query'
  | 'Product Query'
  | 'Others';

/** Entity schema — backend may return any combination of these keys */
export interface EmailEntities {
  order_id?:         string | null;
  invoice_id?:       string | null;
  date_mentioned?:   string | null;
  amount?:           string | null;
  supplier_name?:    string | null;
  product_name?:     string | null;
  generated_reply?:  string | null;
  [key: string]:     string | null | undefined;
}

/**
 * Flat Email shape — matches backend API contract directly.
 * ai_output is no longer nested: category / confidence / entities / reply_body
 * live at the top level so React Query cache keys stay stable.
 */
export interface Email {
  id:             string;       // canonical: was email_id
  subject:        string;
  sender:         string;
  body:           string;
  thread_context: string[];
  status:         EmailStatus;
  category:       EmailCategory | null;
  routing_type:   string | null;
  confidence:     number | null;   // 0-1
  entities:       EmailEntities | null;
  reply_body:     string | null;
  decision_reason: string | null;
  updated_at:     string;          // ISO-8601 — used for WS ordering guard
  created_at:     string;
  attempt_count:  number;
  worker_id:      string | null;
  error_message:  string | null;
}

// ─── Pagination (cursor-based) ────────────────────────────────────────────────

export interface EmailListParams {
  status?: EmailStatus | '';
  cursor?: string;          // server-side cursor for infinite scroll
  limit?:  number;          // default 20
}

export interface EmailPage {
  items:       Email[];
  next_cursor: string | null;
  total:       number;
}

// ─── Metrics ──────────────────────────────────────────────────────────────────

export interface Metrics {
  total_processed:         number;
  auto_sent_total:         number;
  manual_queue_total:      number;
  failed_total:            number;
  fetched_total?:          number;
  processing_total?:       number;
  automation_rate:         number;  // 0-100
  avg_confidence:          number;  // 0-1
  category_counts:         Partial<Record<EmailCategory, number>>;
  processing_duration_p50: number;  // ms
  processing_duration_p95: number;  // ms
  last_updated:            string;
}

// ─── Workers ──────────────────────────────────────────────────────────────────

export type WorkerStatus = 'active' | 'idle' | 'stalled';

export interface Worker {
  worker_id:       string;
  status:          WorkerStatus;
  current_email:   string | null;
  processed_count: number;
  last_heartbeat:  string;
}

// ─── Trace ────────────────────────────────────────────────────────────────────

export type TraceStage =
  | 'INGESTION'
  | 'QUEUE'
  | 'WORKER'
  | 'AI'
  | 'VALIDATION'
  | 'DECISION'
  | 'SEND';

export type TraceStageStatus = 'success' | 'failure' | 'skipped' | 'pending';

export interface TraceStageEntry {
  stage:       TraceStage;
  status:      TraceStageStatus;
  timestamp:   string;
  duration_ms: number | null;
  detail:      Record<string, unknown>;
}

export interface EmailTrace {
  email_id: string;
  stages:   TraceStageEntry[];
}

// ─── DLQ ──────────────────────────────────────────────────────────────────────

export interface DLQEntry {
  email_id:      string;
  subject:       string;
  sender:        string;
  failed_at:     string;
  attempt_count: number;
  last_error:    string;
}

// ─── Actions ──────────────────────────────────────────────────────────────────

export interface ApproveRequest {
  edited_reply?: string;
}

export interface ActionResponse {
  success: boolean;
  message: string;
  email?:  Email;
}

// ─── WebSocket Events (discriminated union — exhaustive) ──────────────────────

export type WSEvent =
  | { type: 'email_updated';   payload: Email }
  | { type: 'metrics_updated'; payload: Metrics }
  | { type: 'worker_updated';  payload: Worker };

// ─── Auth ─────────────────────────────────────────────────────────────────────

export type UserRole = 'admin' | 'reviewer';

export interface AuthUser {
  id:       string;
  name:     string;
  email:    string;
  role:     UserRole;
}

export interface LoginRequest {
  username: string;
  password: string;
}

export interface LoginResponse {
  access_token:  string;
  refresh_token: string;
  expires_in:    number;   // seconds
  user:          AuthUser;
}

export interface RefreshResponse {
  access_token: string;
  expires_in:   number;
}

// ─── RBAC permission map ──────────────────────────────────────────────────────

export type Permission =
  | 'email:approve'
  | 'email:reject'
  | 'email:retry'
  | 'dlq:view'
  | 'dlq:replay'
  | 'metrics:view'
  | 'workers:view';

export const ROLE_PERMISSIONS: Record<UserRole, Permission[]> = {
  reviewer: ['email:approve', 'email:reject', 'metrics:view'],
  admin:    [
    'email:approve', 'email:reject', 'email:retry',
    'dlq:view', 'dlq:replay', 'metrics:view', 'workers:view',
  ],
};
