import { useEffect, useState } from 'react';
import { Search } from 'lucide-react';
import { useUIStore } from '@/store/useStore';
import { useQueryClient } from '@tanstack/react-query';
import { emailKeys } from '@/services/emailService';
import { Button } from '@/components/ui/Button';

export function TopBar() {
  const setSearchQuery = useUIStore((s) => s.setSearchQuery);
  const [value, setValue] = useState('');
  const queryClient = useQueryClient();

  useEffect(() => {
    const handle = setTimeout(() => setSearchQuery(value.trim()), 300);
    return () => clearTimeout(handle);
  }, [value, setSearchQuery]);

  const simulateEmail = async (payload: object) => {
    try {
      const res = await fetch('/api/emails/simulate', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      if (!res.ok) {
        console.error("Simulate failed:", res.status, await res.text());
        return;
      }

      const data = await res.json();
      console.log("SIM RESPONSE:", data);

      queryClient.invalidateQueries({ queryKey: emailKeys.all });
    } catch (err) {
      console.error("Simulate error:", err);
    }
  };

  return (
    <header className="flex h-16 shrink-0 items-center justify-between gap-4 border-b border-borderLine bg-canvas px-6">
      <div className="flex flex-wrap items-center gap-2 flex-1">
        <Button type="button" size="sm" variant="secondary" onClick={() => simulateEmail({
          subject: "Payment Confirmation",
          body: "We have transferred the payment of $5000 via bank transfer",
          sender: "supplier@test.com"
        })}>
          Payment button
        </Button>
        <Button type="button" size="sm" variant="secondary" onClick={() => simulateEmail({
          subject: "Requirement Check",
          body: "How many keyboards do you need for Q2?",
          sender: "supplier@test.com"
        })}>
          Product button
        </Button>
        <Button type="button" size="sm" variant="secondary" onClick={() => simulateEmail({
          subject: "Invoice Request",
          body: "Please send invoice INV-223 for the last shipment",
          sender: "supplier@test.com"
        })}>
          Invoice button
        </Button>
        <Button type="button" size="sm" variant="secondary" onClick={() => simulateEmail({
          subject: "Delivery Timeline",
          body: "Can you confirm the delivery timeline for our order?",
          sender: "supplier@test.com"
        })}>
          General button
        </Button>
      </div>
      <div className="relative w-full max-w-sm shrink-0">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-textSecondary" size={16} />
        <input
          value={value}
          onChange={(event) => setValue(event.target.value)}
          placeholder="Search anything..."
          className="h-10 w-full rounded-xl border border-borderLine bg-white pl-10 pr-4 text-sm text-textPrimary shadow-sm outline-none placeholder:text-textSecondary focus:border-primary focus:ring-1 focus:ring-primary"
        />
      </div>
    </header>
  );
}

