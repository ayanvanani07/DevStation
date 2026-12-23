import { Brain, ChevronDown, ChevronRight } from 'lucide-react';
import { useState } from 'react';

export function ReasoningBlock({ reasoning, defaultOpen = false, streaming = false }) {
  const [open, setOpen] = useState(defaultOpen || streaming);
  if (!reasoning || !String(reasoning).trim()) return null;

  return (
    <div className={`ds-ai-reasoning ${streaming ? 'is-streaming' : ''}`}>
      <button
        type="button"
        className="ds-ai-reasoning__trigger"
        onClick={() => setOpen((v) => !v)}
        aria-expanded={open}
      >
        {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
        <Brain size={13} aria-hidden="true" />
        <span>{streaming ? 'Reasoning live...' : 'Reasoning trace'}</span>
      </button>
      {open && <pre className="ds-ai-reasoning__body">{reasoning}</pre>}
    </div>
  );
}
