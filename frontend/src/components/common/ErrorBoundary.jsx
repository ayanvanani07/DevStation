import { Component } from 'react';
import { Button } from '../ui/Button';

export class ErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, errorMessage: '' };
  }

  static getDerivedStateFromError(error) {
    return {
      hasError: true,
      errorMessage: error instanceof Error ? error.message : 'Unexpected UI rendering failure.',
    };
  }

  componentDidCatch(error, info) {
    console.error('[DevStation UI ErrorBoundary]', error, info);
  }

  handleReload = () => {
    this.setState({ hasError: false, errorMessage: '' });
    if (typeof window !== 'undefined') {
      if (window.location.protocol === 'file:' || window.location.hash.startsWith('#/')) {
        window.location.hash = '#/';
      } else {
        window.history.replaceState(null, '', '/');
      }
    }
  };

  render() {
    if (this.state.hasError) {
      return (
        <div
          style={{
            minHeight: '100vh',
            background: '#09090B',
            color: '#F4F4F5',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '2rem',
          }}
        >
          <div
            style={{
              maxWidth: 520,
              background: '#111113',
              border: '1px solid #27272A',
              borderRadius: 8,
              padding: '1.5rem',
            }}
          >
            <h1 style={{ margin: '0 0 0.5rem', fontSize: '1.2rem' }}>DevStation Interface Recovery</h1>
            <p style={{ margin: '0 0 1rem', color: '#A1A1AA', fontSize: '0.9rem' }}>
              {this.state.errorMessage}
            </p>
            <Button variant="primary" size="sm" onClick={this.handleReload}>
              Return to Overview
            </Button>
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
