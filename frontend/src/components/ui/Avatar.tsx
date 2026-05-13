interface AvatarProps {
  name: string;
  size?: 'sm' | 'md' | 'lg';
}

const sizes = {
  sm: 'h-8 w-8 text-xs',
  md: 'h-10 w-10 text-sm',
  lg: 'h-12 w-12 text-base',
};

const palette = [
  'bg-primary/10 text-primary',
  'bg-success/10 text-success',
  'bg-warning/10 text-warning',
  'bg-danger/10 text-danger',
  'bg-purpleStrip/10 text-purpleStrip',
  'bg-orange/10 text-orange',
];

function colorFor(name: string) {
  let hash = 0;
  for (let i = 0; i < name.length; i++) hash = (hash * 31 + name.charCodeAt(i)) | 0;
  return palette[Math.abs(hash) % palette.length];
}

export function Avatar({ name, size = 'md' }: AvatarProps) {
  const display = name.replace(/<.+>/g, '').trim() || name || '?';
  const initial = display.charAt(0).toUpperCase();
  return (
    <div className={`${sizes[size]} ${colorFor(display)} flex shrink-0 items-center justify-center rounded-full font-semibold`}>
      {initial}
    </div>
  );
}
