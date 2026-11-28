import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Component } from 'react';

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error?.message || 'An unexpected rendering error occurred.',
    };
  }

  handleReset = () => {
    this.setState({ hasError: false, errorMessage: '' });
    if (typeof this.props.onReset === 'function') {
      this.props.onReset();
    }
  };

  render() {
    if (this.state.hasError) {
      if (this.props.fallback) {
        return this.props.fallback;
      }
      return (
        <div className="rounded-3xl border border-[#FFC7C4] bg-[#FFEBE9]/70 p-6 text-center">
          <div className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-white text-[#C8433E] shadow-xs">
            <AlertTriangle className="h-5 w-5" />
          </div>
          <h3 className="mt-3 text-base font-extrabold text-[#252640]">
            {this.props.title || 'Something went wrong'}
          </h3>
          <p className="mt-1 text-xs font-medium text-[#525573]">
            {this.state.errorMessage}
          </p>
          <button
            type="button"
            onClick={this.handleReset}
            className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-[#7357E8] px-4 py-2 text-xs font-bold text-white transition hover:bg-[#5741C8]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Try Again</span>
          </button>
        </div>
      );
    }

    return this.props.children;
  }
}
