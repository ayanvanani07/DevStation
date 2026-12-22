import { AlertTriangle, ArrowLeft, ExternalLink, FileText, RefreshCw, XCircle } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { DeploymentStatusBadge } from '../../components/hosting/DeploymentStatusBadge';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import {
  cancelDeploymentRun,
  fetchDeploymentDetail,
  fetchDeploymentLogs,
  openHostingExternalUrl,
  refreshDeploymentStatus,
} from '../../services/hostingService';
import { HostingNav } from './HostingNav';
import './DeploymentDetail.css';

export function DeploymentDetailPage() {
  const { deploymentId } = useParams();
  const numericId = Number(deploymentId);

  const [detail, setDetail] = useState(null);
  const [logLines, setLogLines] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [refreshing, setRefreshing] = useState(false);
  const [loadingLogs, setLoadingLogs] = useState(false);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [canceling, setCanceling] = useState(false);

  useEffect(() => {
    let active = true;
    fetchDeploymentDetail(numericId)
      .then((d) => {
        if (!active) return;
        setDetail(d);
        if (d.log_summary) {
          setLogLines(d.log_summary.split('\n'));
        }
        setError(null);
      })
      .catch((err) => {
        if (active) {
          setError(err instanceof Error ? err.message : 'Unable to load deployment details.');
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [numericId]);

  const handleRefresh = async () => {
    setRefreshing(true);
    setError(null);
    try {
      const updated = await refreshDeploymentStatus(numericId);
      setDetail(updated);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to refresh status.');
    } finally {
      setRefreshing(false);
    }
  };

  const handleFetchLogs = async () => {
    setLoadingLogs(true);
    setError(null);
    try {
      const res = await fetchDeploymentLogs(numericId);
      setLogLines(res.lines || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to retrieve deployment logs.');
    } finally {
      setLoadingLogs(false);
    }
  };

  const handleConfirmCancel = async () => {
    setCanceling(true);
    setError(null);
    try {
      const updated = await cancelDeploymentRun(numericId, true);
      setDetail(updated);
      setConfirmCancel(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to cancel deployment.');
    } finally {
      setCanceling(false);
    }
  };

  if (loading) {
    return (
      <div className="ds-deployment-detail">
        <HostingNav />
        <div className="ds-empty-state">Loading deployment details...</div>
      </div>
    );
  }

  if (!detail) {
    return (
      <div className="ds-deployment-detail">
        <HostingNav />
        <div className="ds-form__error" role="alert">
          {error || 'Deployment not found.'}
        </div>
      </div>
    );
  }

  const caps = detail.capabilities || {};
  const isActive = ['Queued', 'Building', 'Deploying'].includes(detail.deployment_status);

  return (
    <div className="ds-deployment-detail">
      <HostingNav
        rightSlot={
          <div className="ds-table__actions">
            <Link to="/hosting/deployments">
              <Button variant="secondary" size="sm">
                <ArrowLeft size={13} />
                <span>All Deployments</span>
              </Button>
            </Link>
            <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={refreshing}>
              <RefreshCw size={13} />
              <span>{refreshing ? 'Refreshing...' : 'Refresh Status'}</span>
            </Button>
            {detail.deployment_url && (
              <Button
                variant="secondary"
                size="sm"
                onClick={() => openHostingExternalUrl(detail.deployment_url)}
              >
                <ExternalLink size={13} />
                <span>Open URL</span>
              </Button>
            )}
            <Button
              variant="secondary"
              size="sm"
              disabled={!caps.can_cancel_deployment || !isActive}
              title={
                !caps.can_cancel_deployment
                  ? 'Provider does not support cancelling deployments'
                  : 'Cancel active deployment'
              }
              onClick={() => setConfirmCancel(true)}
            >
              <XCircle size={13} />
              <span>Cancel Deployment</span>
            </Button>
          </div>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card
        title={
          <div className="ds-table__actions">
            <span>{detail.hosted_project_name || `Project #${detail.hosted_project_id}`}</span>
            <DeploymentStatusBadge
              status={detail.deployment_status}
              providerStatus={detail.provider_status}
            />
          </div>
        }
        subtitle={`Deployment ${detail.provider_deployment_id} on ${detail.provider}`}
      >
        <dl className="ds-kv-list">
          <div className="ds-kv-list__row">
            <dt>Provider State</dt>
            <dd className="mono">{detail.provider_status || '—'}</dd>
          </div>
          <div className="ds-kv-list__row">
            <dt>Environment</dt>
            <dd className="mono">{detail.environment}</dd>
          </div>
          <div className="ds-kv-list__row">
            <dt>Branch</dt>
            <dd className="mono">{detail.branch || '—'}</dd>
          </div>
          <div className="ds-kv-list__row">
            <dt>Commit</dt>
            <dd className="mono">{detail.commit_reference || '—'}</dd>
          </div>
          <div className="ds-kv-list__row">
            <dt>Trigger Type</dt>
            <dd>
              <Badge variant="muted">{detail.trigger_type}</Badge>
            </dd>
          </div>
          <div className="ds-kv-list__row">
            <dt>Started At</dt>
            <dd className="mono">
              {detail.started_at ? new Date(detail.started_at).toLocaleString() : '—'}
            </dd>
          </div>
          <div className="ds-kv-list__row">
            <dt>Completed At</dt>
            <dd className="mono">
              {detail.completed_at ? new Date(detail.completed_at).toLocaleString() : '—'}
            </dd>
          </div>
        </dl>
      </Card>

      <Card
        title="Build & Deployment Logs"
        subtitle="Retrieved on demand from provider log APIs."
        actions={
          caps.can_view_logs && (
            <Button variant="secondary" size="sm" onClick={handleFetchLogs} disabled={loadingLogs}>
              <FileText size={13} />
              <span>{loadingLogs ? 'Fetching...' : 'Fetch Provider Logs'}</span>
            </Button>
          )
        }
      >
        {!caps.can_view_logs ? (
          <div className="ds-empty-state">
            {caps.display_name || detail.provider} does not expose streaming deployment logs via
            this API.
          </div>
        ) : logLines.length === 0 ? (
          <div className="ds-empty-state">
            Click &quot;Fetch Provider Logs&quot; to inspect build output from {detail.provider}.
          </div>
        ) : (
          <pre className="ds-deployment-logs mono">{logLines.join('\n')}</pre>
        )}
      </Card>

      <ConfirmDialog
        open={confirmCancel}
        title="Cancel Active Deployment"
        message={`Send cancellation request to ${detail.provider} for deployment ${detail.provider_deployment_id}?`}
        confirmLabel="Cancel Deployment"
        busy={canceling}
        onConfirm={handleConfirmCancel}
        onCancel={() => setConfirmCancel(false)}
      />
    </div>
  );
}
