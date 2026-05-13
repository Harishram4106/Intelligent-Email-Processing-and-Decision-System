export function EmailListSkeleton() {
  return (
    <div className="space-y-3">
      {Array.from({ length: 6 }).map((_, index) => (
        <div key={index} className="animate-pulse rounded-xl border border-borderLine bg-white p-4 shadow-sm">
          <div className="flex gap-3">
            <div className="h-10 w-10 shrink-0 rounded-full bg-borderLine" />
            <div className="flex-1 space-y-2">
              <div className="h-3 w-1/3 rounded bg-borderLine" />
              <div className="h-3 w-2/3 rounded bg-borderLine" />
              <div className="h-3 w-full rounded bg-borderLine" />
              <div className="h-4 w-20 rounded-full bg-borderLine" />
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
