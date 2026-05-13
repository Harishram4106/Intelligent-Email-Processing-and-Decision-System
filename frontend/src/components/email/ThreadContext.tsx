import { useState } from 'react';
import { ChevronDown, ChevronRight } from 'lucide-react';

interface ThreadContextProps {
  context: string[];
}

export function ThreadContext({ context }: ThreadContextProps) {
  const [open, setOpen] = useState(false);
  if (!context || context.length === 0) return null;

  return (
    <div className="rounded-xl border border-borderLine bg-white p-4 shadow-sm">
      <button
        type="button"
        onClick={() => setOpen((value) => !value)}
        className="flex w-full items-center gap-2 text-sm font-semibold text-textPrimary"
      >
        {open ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
        Thread context · {context.length} previous {context.length === 1 ? 'message' : 'messages'}
      </button>
      {open && (
        <div className="mt-3 space-y-3 border-t border-borderLine pt-3">
          {context.map((entry, index) => (
            <p key={index} className="whitespace-pre-wrap text-sm leading-6 text-textSecondary">
              {entry}
            </p>
          ))}
        </div>
      )}
    </div>
  );
}
