import { AlertTriangle, Plus } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { apiClient } from '../../services/apiClient';
import {
  installAutomationTemplate,
  listAutomationTemplates,
} from '../../services/automationService';
import { AutomationNav } from './AutomationNav';
import './Automation.css';

export function TemplatesPage() {
  const navigate = useNavigate();

  const [templates, setTemplates] = useState([]);
  const [projects, setProjects] = useState([]);
  const [projectId, setProjectId] = useState('');
  const [installingId, setInstallingId] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    Promise.all([listAutomationTemplates(), apiClient.get('/projects')])
      .then(([tpls, projRes]) => {
        if (!active) return;
        setTemplates(Array.isArray(tpls) ? tpls : []);
        const plist = projRes.data?.projects || projRes.data || [];
        const safe = Array.isArray(plist) ? plist : [];
        setProjects(safe);
        if (safe.length > 0) setProjectId(String(safe[0].id));
      })
      .catch((err) => {
        if (active) setError(err instanceof Error ? err.message : 'Unable to load templates.');
      });
    return () => {
      active = false;
    };
  }, []);

  const handleInstall = async (tpl) => {
    setInstallingId(tpl.template_id);
    setError(null);
    try {
      const wf = await installAutomationTemplate(tpl.template_id, {
        project_id: projectId ? Number(projectId) : null,
      });
      navigate(`/automation/workflows/${wf.id}`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to install template.');
    } finally {
      setInstallingId(null);
    }
  };

  return (
    <div className="ds-auto-page">
      <AutomationNav
        rightSlot={
          <select
            aria-label="Target project for installed templates"
            className="ds-input"
            value={projectId}
            onChange={(e) => setProjectId(e.target.value)}
          >
            <option value="">Install without project</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        }
      />

      {error && (
        <div className="ds-form__error" role="alert">
          <AlertTriangle size={14} />
          <span>{error}</span>
        </div>
      )}

      <Card title="Workflow Starter Templates" subtitle="All templates use registered DevStation actions and never auto-execute on install.">
        <div className="ds-util-cards">
          {templates.map((tpl) => (
            <div key={tpl.template_id} style={{ border: '1px solid var(--border-primary)', borderRadius: 8, padding: 14, display: 'flex', flexDirection: 'column', gap: 10 }}>
              <div>
                <strong>{tpl.name}</strong>
                <div style={{ fontSize: '12px', color: 'var(--text-secondary)', marginTop: 4 }}>{tpl.description}</div>
              </div>
              <div className="ds-quality-contrib">
                {(tpl.steps || []).map((st, idx) => (
                  <Badge key={idx} variant="neutral">{st.action_type}</Badge>
                ))}
              </div>
              <div>
                <Button
                  variant="primary"
                  size="sm"
                  disabled={installingId === tpl.template_id}
                  onClick={() => handleInstall(tpl)}
                >
                  <Plus size={12} />
                  <span>{installingId === tpl.template_id ? 'Installing...' : 'Install Template'}</span>
                </Button>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
