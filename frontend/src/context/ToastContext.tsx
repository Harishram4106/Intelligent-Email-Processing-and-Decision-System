import {
  createContext,
  useContext,
  useState,
  useCallback,
  useRef,
  type ReactNode,
} from 'react';
import clsx from 'clsx';

// ─── Types ────────────────────────────────────────────────────────────────────

type ToastLevel = 'success' | 'error' | 'warning' | 'info';

interface Toast {
  id:      string;
  message: string;
  level:   ToastLevel;
}

interface ToastContextValue {
  success: (msg: string) => void;
  error:   (msg: string) => void;
  warning: (msg: string) => void;
  info:    (msg: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

// ─── Style map ────────────────────────────────────────────────────────────────

const LEVEL_STYLE: Record<ToastLevel, string> = {
  success: 'border-success/30 bg-success/10 text-success',
  error:   'border-danger/30  bg-danger/10  text-danger',
  warning: 'border-warning/30 bg-warning/10 text-warning',
  info:    'border-primary/30 bg-primary/10 text-primary',
};

const LEVEL_ICON: Record<ToastLevel, string> = {
  success: '✓',
  error:   '✕',
  warning: '⚠',
  info:    'ℹ',
};

// ─── Provider ─────────────────────────────────────────────────────────────────

const TOAST_DURATION_MS = 4_000;

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const idRef = useRef(0);

  const addToast = useCallback((message: string, level: ToastLevel) => {
    const id = String(++idRef.current);
    setToasts((prev) => [...prev, { id, message, level }]);
    setTimeout(
      () => setToasts((prev) => prev.filter((t) => t.id !== id)),
      TOAST_DURATION_MS,
    );
  }, []);

  const value: ToastContextValue = {
    success: (msg) => addToast(msg, 'success'),
    error:   (msg) => addToast(msg, 'error'),
    warning: (msg) => addToast(msg, 'warning'),
    info:    (msg) => addToast(msg, 'info'),
  };

  return (
    <ToastContext.Provider value={value}>
      {children}

      {/* Toast container */}
      <div
        aria-live="polite"
        className="fixed bottom-5 right-5 z-50 flex flex-col gap-2 max-w-sm w-full"
      >
        {toasts.map((t) => (
          <div
            key={t.id}
            role="alert"
            className={clsx(
              'flex items-start gap-2.5 rounded-lg border px-4 py-3 shadow-lg',
              'animate-slide-in text-sm',
              LEVEL_STYLE[t.level],
            )}
          >
            <span className="text-base leading-none mt-px">{LEVEL_ICON[t.level]}</span>
            <span className="flex-1 leading-snug">{t.message}</span>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
}

// ─── Hook ─────────────────────────────────────────────────────────────────────

export function useToast(): ToastContextValue {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error('useToast must be used inside <ToastProvider>');
  return ctx;
}
