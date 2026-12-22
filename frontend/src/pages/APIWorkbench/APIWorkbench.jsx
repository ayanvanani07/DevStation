import { AlertTriangle, Columns2, PanelLeftClose, PanelLeftOpen, Rows2 } from 'lucide-react';
import { useCallback, useEffect, useState } from 'react';
import { useLocation, useNavigate, useParams } from 'react-router-dom';
import { CollectionSidebar } from '../../components/api-workbench/CollectionSidebar';
import { EnvironmentSelector } from '../../components/api-workbench/EnvironmentSelector';
import { RequestBuilder } from '../../components/api-workbench/RequestBuilder';
import { ResponseViewer } from '../../components/api-workbench/ResponseViewer';
import { ConfirmDialog } from '../../components/common/ConfirmDialog';
import { Modal } from '../../components/common/Modal';
import { Button } from '../../components/ui/Button';
import { useToast } from '../../motion';
import {
  createApiCollection,
  createApiFolder,
  deleteSavedApiRequest,
  duplicateSavedApiRequest,
  executeApiRequest,
  fetchApiCollections,
  fetchApiEnvironments,
  fetchSavedRequest,
  fetchSavedRequests,
  saveApiRequest,
  updateSavedApiRequest,
  validateApiRequest,
} from '../../services/apiWorkbenchService';
import { ApiWorkbenchNav } from './ApiWorkbenchNav';
import './APIWorkbench.css';

function createEmptyRequest(collectionId = null) {
  return {
    id: null,
    name: 'Untitled Request',
    method: 'GET',
    url: '',
    collection_id: collectionId,
    folder_id: null,
    configuration: {
      headers: [],
      query_params: [],
      body: {
        type: 'none',
        text: '',
        form_fields: [],
        multipart_fields: [],
      },
      auth: {
        type: 'none',
        token: '',
        username: '',
        password: '',
        api_key_name: '',
        api_key_value: '',
        api_key_location: 'header',
      },
      assertions: [],
      timeout_seconds: 15,
      follow_redirects: true,
      verify_tls: true,
      confirm_insecure_tls: false,
    },
  };
}

function normalizeLoadedRequest(item) {
  const cfg = item.configuration || {};
  return {
    id: item.id,
    name: item.name || 'Saved Request',
    method: item.method || 'GET',
    url: item.url || '',
    collection_id: item.collection_id ?? null,
    folder_id: item.folder_id ?? null,
    configuration: {
      headers: cfg.headers || [],
      query_params: cfg.query_params || [],
      body: cfg.body || { type: 'none', text: '', form_fields: [], multipart_fields: [] },
      auth: cfg.auth || { type: 'none' },
      assertions: cfg.assertions || [],
      timeout_seconds: cfg.timeout_seconds ?? 15,
      follow_redirects: cfg.follow_redirects ?? true,
      verify_tls: cfg.verify_tls ?? true,
      confirm_insecure_tls: cfg.confirm_insecure_tls ?? false,
    },
  };
}

function SaveAsForm({ request, collections, onSave, onCancel, saving }) {
  const [name, setName] = useState(request.name || 'Untitled Request');
  const [collectionId, setCollectionId] = useState(
    request.collection_id ? String(request.collection_id) : ''
  );
  const [folderId, setFolderId] = useState(
    request.folder_id ? String(request.folder_id) : ''
  );
  const [error, setError] = useState(null);

  const selectedCollection = collections.find((c) => String(c.id) === collectionId);
  const availableFolders = selectedCollection?.folders || [];

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!name.trim()) {
      setError('Request name is required.');
      return;
    }
    setError(null);
    await onSave({
      name: name.trim(),
      collection_id: collectionId ? Number(collectionId) : null,
      folder_id: collectionId && folderId ? Number(folderId) : null,
    });
  };

  return (
    <form className="ds-form" onSubmit={handleSubmit}>
      {error && (
        <div className="ds-form__error" role="alert">
          {error}
        </div>
      )}
      <div className="ds-form__field">
        <label htmlFor="save-req-name">Request Name</label>
        <input
          id="save-req-name"
          type="text"
          className="ds-input"
          value={name}
          onChange={(e) => setName(e.target.value)}
          required
        />
      </div>

      <div className="ds-form__grid">
        <div className="ds-form__field">
          <label htmlFor="save-req-col">Collection (optional)</label>
          <select
            id="save-req-col"
            className="ds-input"
            value={collectionId}
            onChange={(e) => {
              setCollectionId(e.target.value);
              setFolderId('');
            }}
          >
            <option value="">Standalone (No collection)</option>
            {collections.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        </div>

        <div className="ds-form__field">
          <label htmlFor="save-req-folder">Folder (optional)</label>
          <select
            id="save-req-folder"
            className="ds-input"
            value={folderId}
            onChange={(e) => setFolderId(e.target.value)}
            disabled={!collectionId || availableFolders.length === 0}
          >
            <option value="">Collection root</option>
            {availableFolders.map((f) => (
              <option key={f.id} value={f.id}>
                {f.name}
              </option>
            ))}
          </select>
        </div>
      </div>

      <div className="ds-form__actions">
        <Button variant="secondary" size="sm" onClick={onCancel} disabled={saving}>
          Cancel
        </Button>
        <Button type="submit" variant="primary" size="sm" disabled={saving}>
          {saving ? 'Saving...' : 'Save Request'}
        </Button>
      </div>
    </form>
  );
}

export function APIWorkbenchPage() {
  const { collectionId, requestId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();

  const [collections, setCollections] = useState([]);
  const [standaloneRequests, setStandaloneRequests] = useState([]);
  const [environments, setEnvironments] = useState([]);
  const [selectedEnvId, setSelectedEnvId] = useState(null);
  const [search, setSearch] = useState('');
  const [layoutMode, setLayoutMode] = useState('split'); // 'split' | 'stacked'
  const [showSidebar, setShowSidebar] = useState(true);
  const { pushToast } = useToast();

  const [request, setRequest] = useState(() => {
    const rerun = location.state?.rerunRequest;
    if (rerun) {
      return normalizeLoadedRequest({
        ...rerun,
        id: null,
      });
    }
    return createEmptyRequest(collectionId ? Number(collectionId) : null);
  });

  const [response, setResponse] = useState(null);
  const [sending, setSending] = useState(false);
  const [saving, setSaving] = useState(false);
  const [execError, setExecError] = useState(null);
  const [validationResult, setValidationResult] = useState(null);
  const [bannerError, setBannerError] = useState(null);
  const [showSaveModal, setShowSaveModal] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState(null);
  const [deleting, setDeleting] = useState(false);

  const loadSidebarData = useCallback(async (searchQuery = '') => {
    const [cols, reqs, envs] = await Promise.all([
      fetchApiCollections(searchQuery),
      fetchSavedRequests(searchQuery ? { search: searchQuery } : {}),
      fetchApiEnvironments(),
    ]);
    setCollections(cols);
    setStandaloneRequests(reqs.filter((r) => !r.collection_id));
    setEnvironments(envs);
    setSelectedEnvId((prev) => {
      if (prev && envs.some((e) => e.id === prev)) return prev;
      const activeEnv = envs.find((e) => e.is_active);
      return activeEnv ? activeEnv.id : null;
    });
  }, []);

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchApiCollections(search),
      fetchSavedRequests(search ? { search } : {}),
      fetchApiEnvironments(),
    ])
      .then(([cols, reqs, envs]) => {
        if (!active) return;
        setCollections(cols);
        setStandaloneRequests(reqs.filter((r) => !r.collection_id));
        setEnvironments(envs);
        setSelectedEnvId((prev) => {
          if (prev && envs.some((e) => e.id === prev)) return prev;
          const activeEnv = envs.find((e) => e.is_active);
          return activeEnv ? activeEnv.id : null;
        });
      })
      .catch((err) => {
        if (active) {
          setBannerError(err instanceof Error ? err.message : 'Unable to load workbench data.');
        }
      });
    return () => {
      active = false;
    };
  }, [search]);

  useEffect(() => {
    if (!requestId) return undefined;
    let active = true;
    fetchSavedRequest(requestId)
      .then((item) => {
        if (active) {
          setRequest(normalizeLoadedRequest(item));
          setResponse(null);
          setExecError(null);
          setValidationResult(null);
        }
      })
      .catch((err) => {
        if (active) {
          setBannerError(err instanceof Error ? err.message : 'Unable to load saved request.');
        }
      });
    return () => {
      active = false;
    };
  }, [requestId]);

  const handleSend = async () => {
    setSending(true);
    setExecError(null);
    setBannerError(null);
    try {
      const result = await executeApiRequest({
        name: request.name || 'Ad-hoc Request',
        method: request.method,
        url: request.url,
        saved_request_id: request.id,
        collection_id: request.collection_id,
        environment_id: selectedEnvId,
        configuration: request.configuration,
      });
      setResponse(result);
    } catch (err) {
      setExecError(err instanceof Error ? err.message : 'Request execution failed.');
    } finally {
      setSending(false);
    }
  };

  const handleValidate = async () => {
    setBannerError(null);
    try {
      const res = await validateApiRequest({
        method: request.method,
        url: request.url,
        environment_id: selectedEnvId,
        collection_id: request.collection_id,
        configuration: request.configuration,
      });
      setValidationResult(res);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Validation check failed.');
    }
  };

  const handleSave = async () => {
    if (!request.url.trim()) {
      setBannerError('Please enter a request URL before saving.');
      return;
    }
    if (!request.id) {
      setShowSaveModal(true);
      return;
    }
    setSaving(true);
    setBannerError(null);
    try {
      const updated = await updateSavedApiRequest(request.id, {
        name: request.name || 'Saved Request',
        method: request.method,
        url: request.url,
        collection_id: request.collection_id,
        folder_id: request.folder_id,
        configuration: request.configuration,
      });
      setRequest(normalizeLoadedRequest(updated));
      await loadSidebarData(search);
      pushToast({ title: 'Request saved', message: updated.name, variant: 'success' });
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Unable to save request.');
    } finally {
      setSaving(false);
    }
  };

  const handleSaveAsConfirm = async ({ name, collection_id, folder_id }) => {
    setSaving(true);
    setBannerError(null);
    try {
      const saved = await saveApiRequest({
        name,
        method: request.method,
        url: request.url,
        collection_id,
        folder_id,
        configuration: request.configuration,
      });
      setRequest(normalizeLoadedRequest(saved));
      setShowSaveModal(false);
      await loadSidebarData(search);
      pushToast({ title: 'Request saved', message: saved.name, variant: 'success' });
      navigate(`/api-workbench/requests/${saved.id}`, { replace: true });
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Unable to save request.');
    } finally {
      setSaving(false);
    }
  };

  const handleSelectRequest = async (item) => {
    setRequest(normalizeLoadedRequest(item));
    setResponse(null);
    setExecError(null);
    setValidationResult(null);
    navigate(`/api-workbench/requests/${item.id}`);
  };

  const handleNewRequest = () => {
    setRequest(createEmptyRequest(collectionId ? Number(collectionId) : null));
    setResponse(null);
    setExecError(null);
    setValidationResult(null);
    navigate('/api-workbench');
  };

  const handleCreateCollection = async (name) => {
    try {
      await createApiCollection({ name });
      await loadSidebarData(search);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Unable to create collection.');
    }
  };

  const handleCreateFolder = async (targetColId, name) => {
    try {
      await createApiFolder(targetColId, { name });
      await loadSidebarData(search);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Unable to create folder.');
    }
  };

  const handleDuplicateRequest = async (id) => {
    try {
      const dup = await duplicateSavedApiRequest(id);
      await loadSidebarData(search);
      setRequest(normalizeLoadedRequest(dup));
      navigate(`/api-workbench/requests/${dup.id}`);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Unable to duplicate request.');
    }
  };

  const handleConfirmDeleteRequest = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      await deleteSavedApiRequest(deleteTarget.id);
      if (request.id === deleteTarget.id) {
        setRequest(createEmptyRequest());
        navigate('/api-workbench', { replace: true });
      }
      setDeleteTarget(null);
      await loadSidebarData(search);
    } catch (err) {
      setBannerError(err instanceof Error ? err.message : 'Unable to delete request.');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="ds-api-workbench">
      <ApiWorkbenchNav
        rightSlot={
          <>
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setShowSidebar((prev) => !prev)}
              title={showSidebar ? 'Hide collections panel' : 'Show collections panel'}
              aria-label={showSidebar ? 'Hide collections panel' : 'Show collections panel'}
            >
              {showSidebar ? <PanelLeftClose size={13} /> : <PanelLeftOpen size={13} />}
              <span>Collections</span>
            </Button>
            <EnvironmentSelector
              environments={environments}
              selectedEnvId={selectedEnvId}
              onChange={setSelectedEnvId}
            />
            <div className="ds-workbench-layout-toggle" role="group" aria-label="Layout orientation">
              <button
                type="button"
                className={`ds-workbench-layout-btn ${layoutMode === 'split' ? 'is-active' : ''}`}
                onClick={() => setLayoutMode('split')}
                title="Side-by-side layout"
                aria-label="Side-by-side layout"
              >
                <Columns2 size={14} />
              </button>
              <button
                type="button"
                className={`ds-workbench-layout-btn ${layoutMode === 'stacked' ? 'is-active' : ''}`}
                onClick={() => setLayoutMode('stacked')}
                title="Stacked layout"
                aria-label="Stacked layout"
              >
                <Rows2 size={14} />
              </button>
            </div>
          </>
        }
      />

      {bannerError && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{bannerError}</span>
        </div>
      )}

      {validationResult && (
        <div
          className={`ds-validation-banner ${validationResult.valid ? 'is-valid' : 'is-invalid'}`}
          role="status"
        >
          <div className="ds-validation-banner__head">
            <strong>{validationResult.valid ? 'Validation Passed' : 'Validation Failed'}</strong>
            <span className="mono">
              Context: {validationResult.client_context}
              {validationResult.resolved_url ? ` • URL: ${validationResult.resolved_url}` : ''}
            </span>
          </div>
          {validationResult.unresolved_variables?.length > 0 && (
            <div className="ds-validation-banner__detail">
              Unresolved variables: {validationResult.unresolved_variables.join(', ')}
            </div>
          )}
          {validationResult.errors?.map((msg, i) => (
            <div key={`err-${i}`} className="ds-validation-banner__error">
              {msg}
            </div>
          ))}
          {validationResult.warnings?.map((msg, i) => (
            <div key={`warn-${i}`} className="ds-validation-banner__warn">
              {msg}
            </div>
          ))}
        </div>
      )}

      <div className={`ds-workbench-grid is-${layoutMode} ${showSidebar ? '' : 'is-no-sidebar'}`}>
        {showSidebar && (
          <div className="ds-workbench-grid__sidebar">
            <CollectionSidebar
              collections={collections}
              standaloneRequests={standaloneRequests}
              selectedRequestId={request.id}
              search={search}
              onSearchChange={setSearch}
              onSelectRequest={handleSelectRequest}
              onNewRequest={handleNewRequest}
              onCreateCollection={handleCreateCollection}
              onCreateFolder={handleCreateFolder}
              onDuplicateRequest={handleDuplicateRequest}
              onDeleteRequest={setDeleteTarget}
            />
          </div>
        )}

        <div className="ds-workbench-grid__main">
          <div className="ds-workbench-grid__editor">
            <div className="ds-workbench-pane">
              <div className="ds-workbench-pane__head">
                <h2>Request</h2>
                <span className="ds-workbench-pane__hint">Press Enter or Ctrl+Enter to send</span>
              </div>
              <div className="ds-workbench-pane__body">
                <RequestBuilder
                  request={request}
                  onChange={setRequest}
                  onSend={handleSend}
                  onValidate={handleValidate}
                  onSave={handleSave}
                  onReset={handleNewRequest}
                  sending={sending}
                  saving={saving}
                  assertionsResult={response?.assertions || null}
                />
              </div>
            </div>
          </div>

          <div className="ds-workbench-grid__response">
            <div className="ds-workbench-pane">
              <div className="ds-workbench-pane__head">
                <h2>Response</h2>
                {response && !sending && (
                  <span className="ds-workbench-pane__hint">
                    {request.method} · {response.final_url}
                  </span>
                )}
              </div>
              <div className="ds-workbench-pane__body">
                <ResponseViewer
                  response={response}
                  loading={sending}
                  error={execError}
                  onUseExample={(url) => setRequest((prev) => ({ ...prev, url }))}
                />
              </div>
            </div>
          </div>
        </div>
      </div>

      <Modal
        open={showSaveModal}
        title="Save API Request"
        subtitle="Persist this request to SQLite for reuse across DevStation sessions."
        onClose={() => setShowSaveModal(false)}
        maxWidth={520}
      >
        <SaveAsForm
          request={request}
          collections={collections}
          onSave={handleSaveAsConfirm}
          onCancel={() => setShowSaveModal(false)}
          saving={saving}
        />
      </Modal>

      <ConfirmDialog
        open={Boolean(deleteTarget)}
        title="Delete Saved Request"
        message={
          deleteTarget
            ? `Delete saved request "${deleteTarget.name}"?`
            : ''
        }
        detail="This removes the request configuration and encrypted request credentials from DevStation."
        confirmLabel="Delete Request"
        busy={deleting}
        onConfirm={handleConfirmDeleteRequest}
        onCancel={() => setDeleteTarget(null)}
      />
    </div>
  );
}
