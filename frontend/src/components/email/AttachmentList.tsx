import { Paperclip, Download } from 'lucide-react';
import { Button } from '@/components/ui/Button';

const sampleAttachments = [
  { name: 'invoice-summary.pdf', size: '245 KB' },
  { name: 'order-details.csv', size: '82 KB' },
];

export function AttachmentList() {
  return (
    <section>
      <h3 className="mb-3 text-sm font-semibold text-textPrimary">Attachments</h3>
      <div className="grid grid-cols-1 gap-3 xl:grid-cols-2">
        {sampleAttachments.map((file) => (
          <div key={file.name} className="flex items-center gap-3 rounded-xl border border-borderLine bg-white p-4 shadow-sm">
            <div className="flex h-10 w-10 items-center justify-center rounded-lg bg-primary/10 text-primary">
              <Paperclip size={18} />
            </div>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium text-textPrimary">{file.name}</p>
              <p className="text-xs text-textSecondary">{file.size}</p>
            </div>
            <Button type="button" variant="secondary" size="sm">
              <Download size={14} /> Download
            </Button>
          </div>
        ))}
      </div>
    </section>
  );
}
