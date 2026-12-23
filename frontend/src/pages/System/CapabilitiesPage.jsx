import { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, RefreshCw } from 'lucide-react';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { LoadingSkeleton } from '../../components/ui/LoadingSkeleton';
import { systemIntelligenceService } from '../../services/systemIntelligenceService';
import { SystemNav } from './SystemNav';
import './System.css';

function stateBadgeClass(state) {
  if (state === 'supported') return 'is-supported';
  if (state === 'degraded') return 'is-degraded';
  if (
    state === 'requires_permission' ||
    state === 'unsupported_platform' ||
    state === 'disabled_by_policy'
  ) {
    return 'is-blocked';
  }
  return '';
}

export function CapabilitiesPage() {
  const [matrix, setMatrix] = useState(null);
  const [stateFilter, setStateFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const handleRefresh = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const payload = await systemIntelligenceService.getCapabilities();
      setMatrix(payload);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to evaluate system capabilities.');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    systemIntelligenceService
      .getCapabilities()
      .then((payload) => {
        if (!active) return;
        setMatrix(payload);
        setError('');
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to evaluate system capabilities.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const categories = useMemo(() => {
    const items = matrix?.capabilities || [];
    return Array.from(new Set(items.map((c) => c.category))).sort();
  }, [matrix]);

  const filteredCapabilities = useMemo(() => {
    const items = matrix?.capabilities || [];
    return items.filter((item) => {
      if (stateFilter && item.state !== stateFilter) return false;
      if (categoryFilter && item.category !== categoryFilter) return false;
      return true;
    });
  }, [matrix, stateFilter, categoryFilter]);

  return (
    <div className="ds-sys-page">
      <div className="ds-sys-header">
        <div>
          <h1 className="ds-sys-title">Capability Matrix</h1>
          <p className="ds-sys-subtitle">
            Truthful per-module capability states evaluated for your OS, architecture, permissions, and client mode.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={loading}>
          <RefreshCw size={14} />
          <span>{loading ? 'Evaluating...' : 'Re-evaluate'}</span>
        </Button>
      </div>

      <SystemNav />

      {error && (
        <div className="ds-sys-banner is-warn" role="alert">
          <AlertTriangle size={16} aria-hidden="true" />
          <span>{error}</span>
        </div>
      )}

      {loading && !matrix ? (
        <LoadingSkeleton variant="card" lines={6} />
      ) : matrix ? (
        <Card
          title={`Evaluated Capabilities (${filteredCapabilities.length})`}
          subtitle={`Host adapter: ${matrix.active_adapter_id} · Client context: ${matrix.client_context}`}
        >
          <div className="ds-sys-toolbar" style={{ marginBottom: 16 }}>
            <label htmlFor="cap-state-filter" className="ds-sys-item__meta">
              State:
            </label>
            <select
              id="cap-state-filter"
              className="ds-sys-select"
              value={stateFilter}
              onChange={(e) => setStateFilter(e.target.value)}
            >
              <option value="">All States</option>
              <option value="supported">supported</option>
              <option value="degraded">degraded</option>
              <option value="requires_dependency">requires_dependency</option>
              <option value="requires_permission">requires_permission</option>
              <option value="disabled_by_policy">disabled_by_policy</option>
              <option value="unsupported_platform">unsupported_platform</option>
            </select>

            <label htmlFor="cap-cat-filter" className="ds-sys-item__meta">
              Category:
            </label>
            <select
              id="cap-cat-filter"
              className="ds-sys-select"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              <option value="">All Categories</option>
              {categories.map((cat) => (
                <option key={cat} value={cat}>
                  {cat}
                </option>
              ))}
            </select>
          </div>

          <div className="ds-sys-list">
            {filteredCapabilities.map((cap) => (
              <div className="ds-sys-item" key={cap.capability_id}>
                <div className="ds-sys-item__head">
                  <div>
                    <span className="ds-sys-item__title">{cap.display_name}</span>{' '}
                    <span className="ds-sys-item__meta mono">({cap.capability_id})</span>
                  </div>
                  <span className={`ds-sys-state ${stateBadgeClass(cap.state)}`}>{cap.state}</span>
                </div>
                <div className="ds-sys-item__meta">{cap.reason}</div>
                <div className="ds-sys-item__meta mono">
                  category={cap.category} · owner={cap.module_owner} · permission={cap.permission_category}
                  {cap.implementation_backend ? ` · backend=${cap.implementation_backend}` : ''}
                </div>
                {cap.remediation && (
                  <div className="ds-sys-item__meta">Remediation: {cap.remediation}</div>
                )}
              </div>
            ))}
          </div>
        </Card>
      ) : null}
    </div>
  );
}
