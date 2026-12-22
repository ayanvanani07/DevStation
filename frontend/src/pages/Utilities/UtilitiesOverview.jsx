import { Link } from 'react-router-dom';
import { Card } from '../../components/ui/Card';
import { UtilitiesNav } from './UtilitiesNav';
import './Utilities.css';

const TOOL_CARDS = [
  {
    to: '/utilities/json',
    title: 'JSON Tools',
    desc: 'Format, validate, minify, structurally compare, and escape/unescape JSON locally.',
  },
  {
    to: '/utilities/yaml',
    title: 'YAML Tools',
    desc: 'Validate, format, and convert between YAML and JSON via local PyYAML.',
  },
  {
    to: '/utilities/encoding',
    title: 'Encoding & Decoding',
    desc: 'UTF-8 Base64, URL percent encoding, HTML entity escaping, and Unicode codepoint inspection.',
  },
  {
    to: '/utilities/text',
    title: 'Text Analysis & Diff',
    desc: 'Word/char/line metrics, line comparison, whitespace visualization, duplicate detection, and case conversion.',
  },
  {
    to: '/utilities/security',
    title: 'Hashes & JWT Inspector',
    desc: 'Local MD5/SHA1/SHA256/SHA512 digests and JWT structure inspection (explicitly unverified).',
  },
  {
    to: '/utilities/developer',
    title: 'UUID, Time, Regex, Cron & Color',
    desc: 'Generate UUID v4, convert Unix timestamps (seconds vs ms), test regex patterns, explain cron, and convert HEX/RGB/HSL.',
  },
];

export function UtilitiesOverviewPage() {
  return (
    <div className="ds-util-page">
      <UtilitiesNav />
      <Card
        title="Developer Utilities Toolkit"
        subtitle="Focused local tools that process input on your machine without sending text to external services."
      >
        <div className="ds-util-cards">
          {TOOL_CARDS.map((card) => (
            <Link key={card.to} to={card.to} className="ds-util-card-link">
              <strong style={{ display: 'block', marginBottom: 6 }}>{card.title}</strong>
              <span style={{ fontSize: '13px', color: 'var(--text-secondary)' }}>{card.desc}</span>
            </Link>
          ))}
        </div>
      </Card>
    </div>
  );
}
