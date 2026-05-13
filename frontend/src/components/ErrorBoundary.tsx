import { Component, type ReactNode, type ErrorInfo } from 'react';

interface Props {
  children:  ReactNode;
  fallback?: ReactNode;
}

interface State {
  hasError: boolean;
  error:    Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  state: State = { hasError: false, error: null };

  static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('[ErrorBoundary]', error, info.componentStack);
  }

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) return this.props.fallback;

      return (
        <div className="flex min-h-screen items-center justify-center bg-canvas p-8">
          <div className="w-full max-w-md rounded-xl border border-danger/20 bg-white p-8 text-center shadow-sm">
            <p className="mb-4 text-4xl">⚡</p>
            <h1 className="mb-2 text-lg font-semibold text-textPrimary">
              Unexpected error
            </h1>
            <p className="mb-6 font-mono text-sm text-textSecondary">
              {this.state.error?.message}
            </p>
            <button
              className="rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary/90"
              onClick={() => window.location.reload()}
            >
              Reload application
            </button>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
