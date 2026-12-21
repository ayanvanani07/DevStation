import { ArrowUp, File, Folder, Lock } from 'lucide-react';
import { useEffect, useState } from 'react';
import { fetchProjectStructure } from '../../services/projectService';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './StructureBrowser.css';

function formatBytes(size) {
  if (size == null) return '—';
  if (size < 1024) return `${size} B`;
  if (size < 1024 * 1024) return `${(size / 1024).toFixed(1)} KB`;
  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

export function StructureBrowser({ projectId }) {
  const [currentPath, setCurrentPath] = useState('');
  const [parentPath, setParentPath] = useState(null);
  const [entries, setEntries] = useState([]);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileContent, setFileContent] = useState(null);
  const [previewBlockedReason, setPreviewBlockedReason] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const loadDirectory = async (relPath = '') => {
    setLoading(true);
    setError(null);
    setSelectedFile(null);
    setFileContent(null);
    setPreviewBlockedReason(null);
    try {
      const res = await fetchProjectStructure(projectId, relPath, false);
      setCurrentPath(res.current_path || '');
      setParentPath(res.parent_path);
      setEntries(res.entries || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unable to browse project directory.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    fetchProjectStructure(projectId, '', false)
      .then((res) => {
        if (!active) return;
        setCurrentPath(res.current_path || '');
        setParentPath(res.parent_path);
        setEntries(res.entries || []);
        setSelectedFile(null);
        setFileContent(null);
        setPreviewBlockedReason(null);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to browse project directory.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const handleEntryClick = async (entry) => {
    if (entry.is_directory) {
      await loadDirectory(entry.relative_path);
      return;
    }

    setSelectedFile(entry);
    setFileContent(null);
    setPreviewBlockedReason(null);

    if (entry.is_sensitive) {
      setPreviewBlockedReason('Sensitive files and secrets are hidden from previews.');
      return;
    }

    try {
      const res = await fetchProjectStructure(projectId, entry.relative_path, true);
      if (res.preview_blocked) {
        setPreviewBlockedReason(res.preview_reason || 'Preview unavailable.');
      } else {
        setFileContent(res.file_content ?? '');
      }
    } catch (err) {
      setPreviewBlockedReason(
        err instanceof Error ? err.message : 'Unable to load file preview.'
      );
    }
  };

  return (
    <div className="ds-browser">
      <div className="ds-browser__toolbar">
        <div className="ds-browser__path mono">/{currentPath || ''}</div>
        {parentPath !== null && (
          <Button variant="secondary" size="sm" onClick={() => loadDirectory(parentPath)}>
            <ArrowUp size={13} />
            <span>Up</span>
          </Button>
        )}
      </div>

      {error && (
        <div className="ds-form__error" role="alert">
          {error}
        </div>
      )}

      <div className="ds-browser__split">
        <div className="ds-browser__list">
          {loading ? (
            <div className="ds-browser__state">Loading directory...</div>
          ) : entries.length === 0 ? (
            <div className="ds-browser__state">Directory is empty.</div>
          ) : (
            <ul className="ds-browser__items">
              {entries.map((entry) => (
                <li key={entry.relative_path}>
                  <button
                    type="button"
                    className={`ds-browser__item ${
                      selectedFile?.relative_path === entry.relative_path ? 'is-selected' : ''
                    }`}
                    onClick={() => handleEntryClick(entry)}
                  >
                    <span className="ds-browser__item-left">
                      {entry.is_directory ? (
                        <Folder size={14} />
                      ) : entry.is_sensitive ? (
                        <Lock size={14} />
                      ) : (
                        <File size={14} />
                      )}
                      <span className="mono">{entry.name}</span>
                    </span>
                    <span className="ds-browser__item-right">
                      {entry.is_sensitive && <Badge variant="muted">Hidden</Badge>}
                      {!entry.is_directory && (
                        <span className="mono">{formatBytes(entry.size)}</span>
                      )}
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="ds-browser__preview">
          {!selectedFile ? (
            <div className="ds-browser__state">
              Select a non-sensitive text file to inspect its contents read-only.
            </div>
          ) : previewBlockedReason ? (
            <div className="ds-browser__state">{previewBlockedReason}</div>
          ) : (
            <div className="ds-browser__code-wrap">
              <div className="ds-browser__preview-title mono">{selectedFile.relative_path}</div>
              <pre className="ds-browser__code mono">{fileContent}</pre>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
