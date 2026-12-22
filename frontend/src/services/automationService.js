import { apiClient, normalizeApiError } from './apiClient';

const EXEC_TIMEOUT = 180000;

async function request(fn) {
  try {
    const res = await fn();
    return res.data;
  } catch (err) {
    throw new Error(normalizeApiError(err), { cause: err });
  }
}

export function automationStatusVariant(status) {
  if (!status) return 'neutral';
  const low = String(status).toLowerCase();
  if (['completed', 'approved'].includes(low)) return 'success';
  if (['running', 'queued', 'pending', 'waiting for approval'].includes(low)) return 'warning';
  if (['failed', 'rejected', 'error'].includes(low)) return 'danger';
  return 'neutral';
}

export function getAutomationDashboard() {
  return request(() => apiClient.get('/automation/dashboard'));
}

export function listWorkflows(params = {}) {
  return request(() => apiClient.get('/automation/workflows', { params }));
}

export function getWorkflow(workflowId) {
  return request(() => apiClient.get(`/automation/workflows/${workflowId}`));
}

export function createWorkflow(payload) {
  return request(() => apiClient.post('/automation/workflows', payload));
}

export function updateWorkflow(workflowId, payload) {
  return request(() => apiClient.put(`/automation/workflows/${workflowId}`, payload));
}

export function deleteWorkflow(workflowId) {
  return request(() => apiClient.delete(`/automation/workflows/${workflowId}`));
}

export function duplicateWorkflow(workflowId) {
  return request(() => apiClient.post(`/automation/workflows/${workflowId}/duplicate`));
}

export function validateWorkflow(workflowId) {
  return request(() => apiClient.post(`/automation/workflows/${workflowId}/validate`));
}

export function dryRunWorkflow(workflowId) {
  return request(() => apiClient.post(`/automation/workflows/${workflowId}/dry-run`));
}

export function executeWorkflow(workflowId, payload = { trigger_source: 'manual', async_run: false }) {
  return request(() =>
    apiClient.post(`/automation/workflows/${workflowId}/execute`, payload, { timeout: EXEC_TIMEOUT })
  );
}

export function listExecutions(params = {}) {
  return request(() => apiClient.get('/automation/executions', { params }));
}

export function getExecution(executionId) {
  return request(() => apiClient.get(`/automation/executions/${executionId}`));
}

export function cancelExecution(executionId) {
  return request(() => apiClient.post(`/automation/executions/${executionId}/cancel`));
}

export function retryExecution(executionId, asyncRun = false) {
  return request(() =>
    apiClient.post(`/automation/executions/${executionId}/retry`, {}, { params: { async_run: asyncRun }, timeout: EXEC_TIMEOUT })
  );
}

export function listAutomationActions() {
  return request(() => apiClient.get('/automation/actions'));
}

export function listAutomationEvents() {
  return request(() => apiClient.get('/automation/events'));
}

export function listAutomationTriggers() {
  return request(() => apiClient.get('/automation/triggers'));
}

export function enableTrigger(triggerId) {
  return request(() => apiClient.post(`/automation/triggers/${triggerId}/enable`));
}

export function disableTrigger(triggerId) {
  return request(() => apiClient.post(`/automation/triggers/${triggerId}/disable`));
}

export function listApprovals(params = {}) {
  return request(() => apiClient.get('/automation/approvals', { params }));
}

export function approveRequest(approvalId, payload = {}) {
  return request(() =>
    apiClient.post(`/automation/approvals/${approvalId}/approve`, payload, { timeout: EXEC_TIMEOUT })
  );
}

export function rejectRequest(approvalId, payload = {}) {
  return request(() => apiClient.post(`/automation/approvals/${approvalId}/reject`, payload));
}

export function listAutomationTemplates() {
  return request(() => apiClient.get('/automation/templates'));
}

export function installAutomationTemplate(templateId, payload = {}) {
  return request(() => apiClient.post(`/automation/templates/${templateId}/install`, payload));
}
