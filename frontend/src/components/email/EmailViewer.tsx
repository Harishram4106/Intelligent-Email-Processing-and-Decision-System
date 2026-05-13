import { Inbox } from 'lucide-react';
import { EmailHeader } from './EmailHeader';
import { EmailBody } from './EmailBody';
import { Button } from '@/components/ui/Button';
import { useEmail } from '@/hooks/useEmailQueries';
import { useUIStore } from '@/store/useStore';

export function EmailViewer() {
  const selectedEmailId = useUIStore((s) => s.selectedEmailId);
  const { data: email, isLoading, isError, refetch } = useEmail(selectedEmailId);

  if (!selectedEmailId) {
    return (
      <section className="flex flex-1 items-center justify-center bg-canvas p-10">
        <div className="max-w-sm text-center">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-primary/10 text-primary">
            <Inbox size={24} />
          </div>
          <h2 className="text-lg font-semibold text-textPrimary">No emails yet. Click 'Simulate Email' to start demo.</h2>
        </div>
      </section>
    );
  }

  if (isLoading) {
    return (
      <section className="flex flex-1 items-center justify-center bg-canvas">
        <div className="h-6 w-6 animate-spin rounded-full border-2 border-borderLine border-t-primary" />
      </section>
    );
  }

  if (isError || !email) {
    return (
      <section className="flex flex-1 flex-col items-center justify-center gap-3 bg-canvas">
        <p className="text-sm text-danger">Failed to load this email.</p>
        <Button type="button" variant="secondary" size="sm" onClick={() => refetch()}>Retry</Button>
      </section>
    );
  }

  return (
    <section className="min-w-0 flex-1 overflow-y-auto bg-canvas p-6">
      <div className="mx-auto flex max-w-4xl flex-col gap-6">
        
        {/* SECTION A — EMAIL CONTENT */}
        <div className="rounded-xl border border-borderLine bg-white p-5 shadow-sm">
          <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-textSecondary border-b pb-2">Section A — Email Content</h3>
          <EmailHeader email={email} />
          <EmailBody body={email.body} />
        </div>

        {/* SECTION B — AI OUTPUT */}
        <div className="rounded-xl border border-borderLine bg-white p-5 shadow-sm">
          <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-textSecondary border-b pb-2">Section B — AI Output</h3>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div><strong>Category:</strong> {email?.category ?? '—'}</div>
            <div><strong>Routing Type:</strong> {email?.routing_type ?? '—'}</div>
            <div><strong>Confidence:</strong> {email?.confidence ?? '—'}</div>
            <div className="col-span-2">
              <strong>Entities:</strong>
              <pre className="mt-2 rounded bg-canvas p-3 text-xs text-textSecondary overflow-auto">
                {JSON.stringify(email?.entities, null, 2)}
              </pre>
            </div>
            <div className="col-span-2">
              <strong>Reply Body:</strong>
              <div className="mt-2 rounded bg-canvas p-3 text-xs text-textSecondary overflow-auto">
                {email?.reply_body || email?.entities?.generated_reply || '(no reply generated)'}
              </div>
            </div>
          </div>
        </div>

        {/* SECTION C — SYSTEM DECISION */}
        <div className="rounded-xl border border-borderLine bg-white p-5 shadow-sm">
          <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-textSecondary border-b pb-2">Section C — System Decision</h3>
          <div className="text-sm">
            <div><strong>Status:</strong> {email?.status ?? '—'}</div>
            <div><strong>Reason:</strong> {email?.decision_reason ?? '—'}</div>
          </div>
        </div>

        {/* SECTION D — FINAL OUTPUT */}
        <div className="rounded-xl border border-borderLine bg-white p-5 shadow-sm">
          <h3 className="mb-4 text-sm font-semibold uppercase tracking-wide text-textSecondary border-b pb-2">Section D — Final Output</h3>
          
          {email?.routing_type === 'payment_request' && (
            <div className="rounded-lg border border-red-200 bg-red-50 p-4">
              <p style={{ color: 'red', fontWeight: 'bold', marginBottom: '8px' }}>⚠ Payment Request — Manual Review Required</p>
              <p className="text-sm text-gray-700">{email?.reply_body || 'This payment request has been forwarded to our finance team for manual review. They will contact you within 24 hours.'}</p>
            </div>
          )}

          {email?.routing_type === 'product_query' && (
            <div>
              <strong>DB Response:</strong> {email?.reply_body || email?.entities?.generated_reply || '—'}
            </div>
          )}

          {email?.routing_type === 'invoice_request' && (
            <div>
              <p>✅ Invoice Generated</p>
              <button onClick={() => {
                const invoiceId = email?.entities?.invoice_id || 'INV-001';
                window.open(`http://localhost:8000/api/invoice/${invoiceId}`);
              }}>
                Download Invoice PDF
              </button>
            </div>
          )}

          {(email?.routing_type === 'general_reply' || !email?.routing_type) && (
            <div className="rounded-lg border border-blue-200 bg-blue-50 p-4">
              <p style={{ fontWeight: 'bold', marginBottom: '8px' }}>🧠 AI Response</p>
              <p className="text-sm text-gray-700">{email?.reply_body || email?.entities?.generated_reply || '(no reply generated)'}</p>
            </div>
          )}
        </div>

      </div>
    </section>
  );
}
