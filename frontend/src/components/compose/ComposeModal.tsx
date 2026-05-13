import { useEffect, useState } from 'react';
import { X, Send } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { useComposeEmail } from '@/hooks/useEmailQueries';
import { useUIStore } from '@/store/useStore';

export function ComposeModal() {
  const open       = useUIStore((s) => s.composeOpen);
  const setOpen    = useUIStore((s) => s.setComposeOpen);
  const compose    = useComposeEmail();

  const [to, setTo] = useState('');
  const [subject, setSubject] = useState('');
  const [body, setBody] = useState('');

  useEffect(() => {
    if (!open) {
      setTo('');
      setSubject('');
      setBody('');
    }
  }, [open]);

  if (!open) return null;

  const valid = to.trim().length > 2 && subject.trim() && body.trim();

  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-textPrimary/30 px-4">
      <div className="w-full max-w-2xl overflow-hidden rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-borderLine px-5 py-3">
          <h2 className="text-sm font-semibold text-textPrimary">New message</h2>
          <button
            type="button"
            onClick={() => setOpen(false)}
            className="rounded-lg p-1 text-textSecondary hover:bg-canvas hover:text-textPrimary"
          >
            <X size={16} />
          </button>
        </div>

        <form
          className="flex flex-col gap-3 p-5"
          onSubmit={(event) => {
            event.preventDefault();
            if (!valid) return;
            compose.mutate(
              { to: to.trim(), subject: subject.trim(), body: body.trim() },
              { onSuccess: () => setOpen(false) },
            );
          }}
        >
          <input
            value={to}
            onChange={(event) => setTo(event.target.value)}
            placeholder="To"
            className="rounded-lg border border-borderLine bg-white px-3 py-2 text-sm text-textPrimary outline-none focus:border-primary focus:ring-1 focus:ring-primary"
          />
          <input
            value={subject}
            onChange={(event) => setSubject(event.target.value)}
            placeholder="Subject"
            className="rounded-lg border border-borderLine bg-white px-3 py-2 text-sm text-textPrimary outline-none focus:border-primary focus:ring-1 focus:ring-primary"
          />
          <textarea
            value={body}
            onChange={(event) => setBody(event.target.value)}
            placeholder="Write your message..."
            className="min-h-48 resize-none rounded-lg border border-borderLine bg-white px-3 py-2 text-sm text-textPrimary outline-none focus:border-primary focus:ring-1 focus:ring-primary"
          />

          <div className="flex justify-end gap-2 pt-1">
            <Button type="button" variant="secondary" onClick={() => setOpen(false)} disabled={compose.isPending}>
              Discard
            </Button>
            <Button type="submit" disabled={!valid || compose.isPending}>
              <Send size={14} /> {compose.isPending ? 'Sending...' : 'Send'}
            </Button>
          </div>
        </form>
      </div>
    </div>
  );
}
