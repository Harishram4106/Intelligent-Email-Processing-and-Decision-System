interface EmailBodyProps {
  body: string;
}

export function EmailBody({ body }: EmailBodyProps) {
  return (
    <div className="rounded-xl border border-borderLine bg-white p-6 shadow-sm">
      <div className="whitespace-pre-wrap text-sm leading-7 text-textPrimary">
        {body || 'No body content.'}
      </div>
    </div>
  );
}
