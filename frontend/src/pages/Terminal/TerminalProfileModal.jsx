import { ShieldAlert, Trash2 } from 'lucide-react';
import { useState } from 'react';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';

export function TerminalProfileModal({
  open,
  shells = [],
  profiles = [],
  onCreateProfile,
  onDeleteProfile,
  onClose,
}) {
  const [name, setName] = useState('');
  const [shellType, setShellType] = useState('powershell');
  const [startingDir, setStartingDir] = useState('');
  const [startupCommand, setStartupCommand] = useState('');
  const [startupApproved, setStartupApproved] = useState(false);
  const [fontSize, setFontSize] = useState(13);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState(null);

  async function handleSave(e) {
    e.preventDefault();
    if (!name.trim()) return;
    if (startupCommand.trim() && !startupApproved) {
      setError('Confirm startup command approval before saving a profile with an automatic startup command.');
      return;
    }
    setSaving(true);
    setError(null);
    try {
      await onCreateProfile({
        name: name.trim(),
        shell_type: shellType,
        starting_directory: startingDir.trim() || null,
        startup_command: startupCommand.trim() || null,
        startup_approved: Boolean(startupCommand.trim() && startupApproved),
        font_size: Number(fontSize) || 13,
      });
      setName('');
      setStartingDir('');
      setStartupCommand('');
      setStartupApproved(false);
    } catch (err) {
      setError(err?.response?.data?.detail || err?.message || 'Failed to save terminal profile.');
    } finally {
      setSaving(false);
    }
  }

  return (
    <Modal open={open} title="Terminal Profiles" onClose={onClose} maxWidth={640}>
      <div className="ds-term-profiles">
        <form className="ds-term-profiles__form" onSubmit={handleSave}>
          {error && <div className="ds-banner ds-banner--error">{error}</div>}
          <div className="ds-form-grid">
            <label className="ds-field">
              <span>Profile Name</span>
              <input
                className="ds-input"
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. FastAPI Dev PowerShell"
                required
              />
            </label>
            <label className="ds-field">
              <span>Shell</span>
              <select
                className="ds-input"
                value={shellType}
                onChange={(e) => setShellType(e.target.value)}
              >
                {shells.map((sh) => (
                  <option key={sh.shell_type} value={sh.shell_type} disabled={!sh.available}>
                    {sh.display_name} {!sh.available ? '(Unavailable)' : ''}
                  </option>
                ))}
              </select>
            </label>
          </div>
          <div className="ds-form-grid">
            <label className="ds-field">
              <span>Starting Directory (Optional)</span>
              <input
                className="ds-input mono"
                value={startingDir}
                onChange={(e) => setStartingDir(e.target.value)}
                placeholder="Default: Home or selected project"
              />
            </label>
            <label className="ds-field">
              <span>Font Size (px)</span>
              <input
                type="number"
                min={10}
                max={24}
                className="ds-input"
                value={fontSize}
                onChange={(e) => setFontSize(e.target.value)}
              />
            </label>
          </div>
          <label className="ds-field">
            <span>Optional Startup Command</span>
            <input
              className="ds-input mono"
              value={startupCommand}
              onChange={(e) => setStartupCommand(e.target.value)}
              placeholder="Never auto-runs unless explicitly approved"
            />
          </label>
          {startupCommand.trim() && (
            <label className="ds-term-profiles__approval">
              <input
                type="checkbox"
                checked={startupApproved}
                onChange={(e) => setStartupApproved(e.target.checked)}
              />
              <span>
                <ShieldAlert size={13} style={{ verticalAlign: '-2px', marginRight: 4 }} />
                I explicitly approve running this startup command when opening sessions with this profile.
              </span>
            </label>
          )}
          <div className="ds-modal-actions">
            <Button type="submit" variant="primary" size="sm" disabled={saving || !name.trim()}>
              {saving ? 'Saving...' : 'Save Profile'}
            </Button>
          </div>
        </form>

        <div className="ds-term-profiles__list">
          <h4>Saved Profiles ({profiles.length})</h4>
          {profiles.length === 0 ? (
            <div className="ds-term-profiles__empty">No saved terminal profiles yet.</div>
          ) : (
            profiles.map((p) => (
              <div key={p.id} className="ds-term-profiles__item">
                <div>
                  <div className="ds-term-profiles__item-title">
                    <strong>{p.name}</strong>
                    <Badge variant="muted">
                      <span className="mono">{p.shell_type}</span>
                    </Badge>
                  </div>
                  <div className="ds-term-profiles__item-meta mono">
                    {p.font_size}px · {p.starting_directory || 'Home / Project default'}
                  </div>
                </div>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => onDeleteProfile(p.id)}
                  aria-label={`Delete profile ${p.name}`}
                >
                  <Trash2 size={14} />
                </Button>
              </div>
            ))
          )}
        </div>
      </div>
    </Modal>
  );
}
