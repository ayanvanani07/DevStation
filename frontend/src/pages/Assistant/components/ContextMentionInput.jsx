import { AtSign, FileCode2, Paperclip, RotateCw, Send, Slash, Square } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Button } from '../../../components/ui/Button';
import { fetchContextFiles } from '../../../services/aiService';

const SLASH_COMMANDS = [
  { cmd: '/explain', mode: 'code', label: 'Explain selected code or file' },
  { cmd: '/fix', mode: 'debug', label: 'Diagnose error and propose fix' },
  { cmd: '/review', mode: 'review', label: 'Code review for bugs & security' },
  { cmd: '/test', mode: 'testing', label: 'Analyze or generate tests' },
  { cmd: '/docs', mode: 'docs', label: 'Draft accurate Markdown docs' },
  { cmd: '/tool', mode: null, action: 'tools', label: 'Open DevStation Tools inspector' },
];

export function ContextMentionInput({
  value,
  onChange,
  onSubmit,
  onStopStreaming,
  onRegenerate,
  canRegenerate = false,
  streaming = false,
  disabled = false,
  projectId = '',
  attachedFiles = [],
  onAttachFile,
  onSelectMode,
  onOpenInspectorTab,
  lastUserPrompt = '',
  textareaRef: externalRef = null,
}) {
  const internalRef = useRef(null);
  const inputRef = externalRef || internalRef;

  const [mentionQuery, setMentionQuery] = useState(null);
  const [mentionFiles, setMentionFiles] = useState([]);
  const [slashOpen, setSlashOpen] = useState(false);
  const [activeIdx, setActiveIdx] = useState(0);

  useEffect(() => {
    if (mentionQuery === null || !projectId) {
      return undefined;
    }
    let active = true;
    const timer = window.setTimeout(() => {
      Promise.resolve(fetchContextFiles?.(Number(projectId), mentionQuery))
        .then((files) => {
          if (active) {
            setMentionFiles(Array.isArray(files) ? files : []);
            setActiveIdx(0);
          }
        })
        .catch(() => {
          if (active) setMentionFiles([]);
        });
    }, 120);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [mentionQuery, projectId]);

  const filteredSlash = SLASH_COMMANDS.filter((item) => {
    if (!slashOpen) return false;
    const token = value.trim().toLowerCase().split(/\s+/)[0] || '/';
    return item.cmd.startsWith(token);
  });

  function detectTriggers(nextVal) {
    const trimmedStart = nextVal.trimStart();
    if (trimmedStart.startsWith('/') && !trimmedStart.includes(' ')) {
      setSlashOpen(true);
    } else {
      setSlashOpen(false);
    }
    const atMatch = /(?:^|\s)@([A-Za-z0-9_./-]*)$/.exec(nextVal);
    if (atMatch && projectId) {
      setMentionQuery(atMatch[1]);
    } else {
      setMentionQuery(null);
      setMentionFiles([]);
    }
  }

  function applyMention(relPath) {
    const nextVal = value.replace(/@([A-Za-z0-9_./-]*)$/, `@${relPath} `);
    onChange(nextVal);
    setMentionQuery(null);
    setMentionFiles([]);
    onAttachFile?.(relPath);
    inputRef.current?.focus();
  }

  function applySlash(item) {
    setSlashOpen(false);
    if (item.action === 'tools') {
      onChange('');
      onOpenInspectorTab?.('tools');
      return;
    }
    if (item.mode) {
      onSelectMode?.(item.mode);
    }
    const stripped = value.replace(/^\s*\/\S*\s*/, '');
    onChange(stripped);
    inputRef.current?.focus();
  }

  return (
    <form
      className="ds-ai-composer"
      onSubmit={(e) => {
        e.preventDefault();
        setSlashOpen(false);
        setMentionQuery(null);
        onSubmit();
      }}
    >
      {slashOpen && filteredSlash.length > 0 && (
        <div className="ds-ai-autocomplete" role="listbox" aria-label="Slash commands">
          {filteredSlash.map((item, idx) => (
            <button
              key={item.cmd}
              type="button"
              className={`ds-ai-autocomplete__item ${idx === activeIdx ? 'is-active' : ''}`}
              onClick={() => applySlash(item)}
            >
              <Slash size={12} aria-hidden="true" />
              <strong className="mono">{item.cmd}</strong>
              <span className="ds-muted-text">{item.label}</span>
            </button>
          ))}
        </div>
      )}

      {mentionQuery !== null && mentionFiles.length > 0 && (
        <div className="ds-ai-autocomplete" role="listbox" aria-label="Project file mentions">
          {mentionFiles.map((file, idx) => (
            <button
              key={file}
              type="button"
              className={`ds-ai-autocomplete__item ${idx === activeIdx ? 'is-active' : ''}`}
              onClick={() => applyMention(file)}
            >
              <FileCode2 size={12} aria-hidden="true" />
              <span className="mono">{file}</span>
            </button>
          ))}
        </div>
      )}

      {attachedFiles.length > 0 && (
        <div className="ds-ai-composer__attachments">
          {attachedFiles.map((fp) => (
            <span key={fp} className="ds-ai-chip is-info">
              <AtSign size={10} />
              <span className="mono">{fp}</span>
            </span>
          ))}
        </div>
      )}

      <textarea
        ref={inputRef}
        className="ds-input ds-ai-composer__textarea"
        rows={3}
        value={value}
        onChange={(e) => {
          onChange(e.target.value);
          detectTriggers(e.target.value);
        }}
        onKeyDown={(e) => {
          if (slashOpen && filteredSlash.length > 0) {
            if (e.key === 'ArrowDown') {
              e.preventDefault();
              setActiveIdx((i) => (i + 1) % filteredSlash.length);
              return;
            }
            if (e.key === 'ArrowUp') {
              e.preventDefault();
              setActiveIdx((i) => (i - 1 + filteredSlash.length) % filteredSlash.length);
              return;
            }
            if (e.key === 'Tab' || e.key === 'Enter') {
              e.preventDefault();
              applySlash(filteredSlash[activeIdx] || filteredSlash[0]);
              return;
            }
          }
          if (mentionQuery !== null && mentionFiles.length > 0) {
            if (e.key === 'ArrowDown') {
              e.preventDefault();
              setActiveIdx((i) => (i + 1) % mentionFiles.length);
              return;
            }
            if (e.key === 'ArrowUp') {
              e.preventDefault();
              setActiveIdx((i) => (i - 1 + mentionFiles.length) % mentionFiles.length);
              return;
            }
            if (e.key === 'Tab' || (e.key === 'Enter' && !e.ctrlKey && !e.metaKey)) {
              e.preventDefault();
              applyMention(mentionFiles[activeIdx] || mentionFiles[0]);
              return;
            }
          }
          if (e.key === 'Escape') {
            setSlashOpen(false);
            setMentionQuery(null);
            if (streaming) onStopStreaming?.();
            return;
          }
          if (e.key === 'ArrowUp' && !value.trim() && lastUserPrompt) {
            e.preventDefault();
            onChange(lastUserPrompt);
            return;
          }
          if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
            e.preventDefault();
            setSlashOpen(false);
            setMentionQuery(null);
            onSubmit();
          }
        }}
        placeholder="Ask DevStation AI (type @ for files, / for commands — suggestions require approval)..."
        disabled={streaming || disabled}
      />

      <div className="ds-ai-composer__bar">
        <div className="ds-ai-btn-row">
          <Button
            type="button"
            variant="ghost"
            size="sm"
            onClick={() => onOpenInspectorTab?.('context')}
            title="Attach project context"
          >
            <Paperclip size={13} />
            <span>Context</span>
          </Button>
          {canRegenerate && !streaming ? (
            <Button type="button" variant="secondary" size="sm" onClick={onRegenerate}>
              <RotateCw size={12} />
              <span>Regenerate / Retry</span>
            </Button>
          ) : (
            <span className="ds-ai-composer__hint">
              Ctrl+Enter send · @ file · / command · ↑ recall
            </span>
          )}
        </div>
        <div className="ds-ai-btn-row">
          {streaming ? (
            <Button type="button" variant="secondary" size="sm" onClick={onStopStreaming}>
              <Square size={12} />
              <span>Stop Generation</span>
            </Button>
          ) : (
            <Button type="submit" variant="primary" size="sm" disabled={!value.trim() || disabled}>
              <Send size={13} />
              <span>Send Prompt</span>
            </Button>
          )}
        </div>
      </div>
    </form>
  );
}
