import { useRef, useCallback } from 'react';

/**
 * Returns a debounced version of `fn`.
 * Prevents double-click / accidental duplicate mutations.
 *
 * @param fn   Function to debounce
 * @param wait Debounce window in ms (default 300)
 */
export function useDebounce<T extends unknown[]>(
  fn:   (...args: T) => void,
  wait: number = 300,
): (...args: T) => void {
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  return useCallback(
    (...args: T) => {
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => fn(...args), wait);
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [fn, wait],
  );
}
