import { Badge } from '../ui/Badge';

export function DeploymentStatusBadge({ status, providerStatus = null }) {
  const variant =
    status === 'Ready'
      ? 'success'
      : status === 'Failed'
        ? 'error'
        : status === 'Queued' || status === 'Building' || status === 'Deploying'
          ? 'warning'
          : 'muted';

  return (
    <Badge variant={variant} title={providerStatus ? `Provider state: ${providerStatus}` : status}>
      <span>{status || 'Unknown'}</span>
    </Badge>
  );
}
