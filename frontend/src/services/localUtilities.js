/**
 * Local in-browser developer utilities (JSON, Encoding, Text, UUID, Timestamp, Color, Cron).
 * No user data leaves the desktop application.
 */

export function processJsonTool(input, mode, compareInput = '') {
  if (!input.trim() && mode !== 'compare') {
    throw new Error('JSON input cannot be empty.');
  }
  if (mode === 'unescape') {
    try {
      const parsed = JSON.parse(input.trim().startsWith('"') ? input.trim() : `"${input}"`);
      return typeof parsed === 'string' ? parsed : JSON.stringify(parsed, null, 2);
    } catch {
      throw new Error('Unable to unescape JSON string.');
    }
  }
  if (mode === 'escape') {
    return JSON.stringify(input);
  }

  let parsedA;
  try {
    parsedA = JSON.parse(input);
  } catch (err) {
    throw new Error(`Invalid JSON: ${err.message}`, { cause: err });
  }

  if (mode === 'validate') {
    const kind = Array.isArray(parsedA) ? `Array (${parsedA.length} items)` : typeof parsedA;
    return `Valid JSON (${kind}).`;
  }
  if (mode === 'format') {
    return JSON.stringify(parsedA, null, 2);
  }
  if (mode === 'minify') {
    return JSON.stringify(parsedA);
  }
  if (mode === 'compare') {
    let parsedB;
    try {
      parsedB = JSON.parse(compareInput);
    } catch (err) {
      throw new Error(`Second JSON input invalid: ${err.message}`, { cause: err });
    }
    const diffs = [];
    const walk = (a, b, path = '$') => {
      if (JSON.stringify(a) === JSON.stringify(b)) return;
      if (
        a &&
        b &&
        typeof a === 'object' &&
        typeof b === 'object' &&
        !Array.isArray(a) &&
        !Array.isArray(b)
      ) {
        const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
        for (const k of keys) {
          if (!(k in a)) diffs.push(`+ ${path}.${k}: ${JSON.stringify(b[k])}`);
          else if (!(k in b)) diffs.push(`- ${path}.${k}: ${JSON.stringify(a[k])}`);
          else walk(a[k], b[k], `${path}.${k}`);
        }
      } else {
        diffs.push(`~ ${path}: ${JSON.stringify(a)} -> ${JSON.stringify(b)}`);
      }
    };
    walk(parsedA, parsedB);
    return diffs.length === 0 ? 'Both JSON documents are structurally identical.' : diffs.join('\n');
  }
  return JSON.stringify(parsedA, null, 2);
}

export function encodeDecodeText(input, mode) {
  if (mode === 'b64_encode') {
    const bytes = new TextEncoder().encode(input);
    let bin = '';
    bytes.forEach((b) => {
      bin += String.fromCharCode(b);
    });
    return btoa(bin);
  }
  if (mode === 'b64_decode') {
    try {
      const bin = atob(input.trim());
      const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
      return new TextDecoder('utf-8', { fatal: true }).decode(bytes);
    } catch (err) {
      throw new Error('Invalid Base64 input.', { cause: err });
    }
  }
  if (mode === 'url_encode') {
    return encodeURIComponent(input);
  }
  if (mode === 'url_decode') {
    try {
      return decodeURIComponent(input);
    } catch (err) {
      throw new Error('Malformed percent-encoded URL string.', { cause: err });
    }
  }
  if (mode === 'html_encode') {
    return input
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }
  if (mode === 'html_decode') {
    const map = { '&amp;': '&', '&lt;': '<', '&gt;': '>', '&quot;': '"', '&#39;': "'" };
    return input.replace(/&(amp|lt|gt|quot|#39);/g, (m) => map[m] || m);
  }
  if (mode === 'unicode') {
    return Array.from(input)
      .slice(0, 200)
      .map((ch) => `U+${ch.codePointAt(0).toString(16).toUpperCase().padStart(4, '0')}  ${ch}`)
      .join('\n');
  }
  return input;
}

export function analyzeAndTransformText(input, compareInput = '', mode = 'metrics') {
  const lines = input.length === 0 ? [] : input.split(/\r?\n/);
  const words = input.trim() ? input.trim().split(/\s+/).length : 0;
  const counts = new Map();
  for (const line of lines) {
    counts.set(line, (counts.get(line) || 0) + 1);
  }
  const duplicates = Array.from(counts.entries())
    .filter(([, count]) => count > 1)
    .map(([line, count]) => `${count}x: ${line}`);

  let output;
  if (mode === 'whitespace') {
    output = input
      .replace(/ /g, '·')
      .replace(/\t/g, '→   ')
      .replace(/\r/g, '␍')
      .replace(/\n/g, '↵\n');
  } else if (mode === 'duplicates') {
    output = duplicates.length > 0 ? duplicates.join('\n') : 'No duplicate lines found.';
  } else if (mode === 'compare') {
    const aLines = lines;
    const bLines = compareInput.length === 0 ? [] : compareInput.split(/\r?\n/);
    const maxLen = Math.max(aLines.length, bLines.length);
    const diffs = [];
    for (let i = 0; i < maxLen; i++) {
      if (aLines[i] !== bLines[i]) {
        diffs.push(`Line ${i + 1}:\n  - ${aLines[i] ?? '<EOF>'}\n  + ${bLines[i] ?? '<EOF>'}`);
      }
    }
    output = diffs.length === 0 ? 'Both text blocks are identical.' : diffs.join('\n');
  } else if (mode === 'upper') {
    output = input.toUpperCase();
  } else if (mode === 'lower') {
    output = input.toLowerCase();
  } else if (mode === 'snake') {
    output = input
      .replace(/([a-z0-9])([A-Z])/g, '$1_$2')
      .replace(/[\s-]+/g, '_')
      .toLowerCase();
  } else if (mode === 'kebab') {
    output = input
      .replace(/([a-z0-9])([A-Z])/g, '$1-$2')
      .replace(/[\s_]+/g, '-')
      .toLowerCase();
  } else if (mode === 'camel') {
    output = input
      .toLowerCase()
      .replace(/[-_\s]+(.)?/g, (_, c) => (c ? c.toUpperCase() : ''));
  } else {
    output = `Lines: ${lines.length} | Words: ${words} | Characters: ${input.length} | Duplicate unique lines: ${duplicates.length}`;
  }

  return {
    lines: lines.length,
    words,
    characters: input.length,
    duplicateCount: duplicates.length,
    output,
  };
}

export function generateUuidV4() {
  if (typeof globalThis.crypto?.randomUUID === 'function') {
    return globalThis.crypto.randomUUID();
  }
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => {
    const r = Math.floor(Math.random() * 16);
    const v = c === 'x' ? r : (r & 0x3) | 0x8;
    return v.toString(16);
  });
}

export function convertTimestamp(rawInput, unit = 'auto') {
  const cleaned = String(rawInput || '').trim();
  if (!cleaned) {
    const nowMs = Date.now();
    return {
      unitDetected: 'milliseconds',
      seconds: Math.floor(nowMs / 1000),
      milliseconds: nowMs,
      isoUtc: new Date(nowMs).toISOString(),
      localString: new Date(nowMs).toLocaleString(),
    };
  }

  if (/^-?\d+$/.test(cleaned)) {
    const num = Number(cleaned);
    let ms;
    let detected;
    if (unit === 'seconds' || (unit === 'auto' && Math.abs(num) < 1e11)) {
      ms = num * 1000;
      detected = 'seconds';
    } else {
      ms = num;
      detected = 'milliseconds';
    }
    const d = new Date(ms);
    if (Number.isNaN(d.getTime())) throw new Error('Numeric timestamp is out of range.');
    return {
      unitDetected: detected,
      seconds: Math.floor(ms / 1000),
      milliseconds: ms,
      isoUtc: d.toISOString(),
      localString: d.toLocaleString(),
    };
  }

  const parsed = Date.parse(cleaned);
  if (Number.isNaN(parsed)) {
    throw new Error('Provide an integer Unix timestamp (seconds or ms) or a valid ISO/date string.');
  }
  return {
    unitDetected: 'date_string',
    seconds: Math.floor(parsed / 1000),
    milliseconds: parsed,
    isoUtc: new Date(parsed).toISOString(),
    localString: new Date(parsed).toLocaleString(),
  };
}

export function convertColorHex(hexInput) {
  const cleaned = hexInput.trim().replace(/^#/, '');
  if (!/^[0-9a-fA-F]{6}$/.test(cleaned)) {
    throw new Error('Enter a valid 6-digit HEX color (e.g. #18181B).');
  }
  const r = parseInt(cleaned.slice(0, 2), 16);
  const g = parseInt(cleaned.slice(2, 4), 16);
  const b = parseInt(cleaned.slice(4, 6), 16);

  const rn = r / 255;
  const gn = g / 255;
  const bn = b / 255;
  const max = Math.max(rn, gn, bn);
  const min = Math.min(rn, gn, bn);
  const l = (max + min) / 2;
  let h = 0;
  let s = 0;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    if (max === rn) h = (gn - bn) / d + (gn < bn ? 6 : 0);
    else if (max === gn) h = (bn - rn) / d + 2;
    else h = (rn - gn) / d + 4;
    h /= 6;
  }

  return {
    hex: `#${cleaned.toUpperCase()}`,
    rgb: `rgb(${r}, ${g}, ${b})`,
    hsl: `hsl(${Math.round(h * 360)}, ${Math.round(s * 100)}%, ${Math.round(l * 100)}%)`,
  };
}

export function explainCronExpression(expr) {
  const parts = (expr || '').trim().split(/\s+/);
  if (parts.length !== 5) {
    throw new Error('Standard 5-field cron expression required: minute hour day-of-month month day-of-week.');
  }
  const [min, hour, dom, month, dow] = parts;
  const fieldPattern = /^(\*(\/\d+)?|\d+(-\d+)?(\/\d+)?)(,(\*(\/\d+)?|\d+(-\d+)?(\/\d+)?))*$/;
  const labels = ['Minute (0-59)', 'Hour (0-23)', 'Day of Month (1-31)', 'Month (1-12)', 'Day of Week (0-7)'];
  for (let i = 0; i < 5; i++) {
    if (!fieldPattern.test(parts[i])) {
      throw new Error(`Invalid syntax in ${labels[i]}: '${parts[i]}'`);
    }
  }
  const describe = (val, unit) => {
    if (val === '*') return `every ${unit}`;
    if (val.startsWith('*/')) return `every ${val.slice(2)} ${unit}(s)`;
    return `at ${unit} ${val}`;
  };
  return {
    valid: true,
    fields: { minute: min, hour, dayOfMonth: dom, month, dayOfWeek: dow },
    explanation: `Runs ${describe(min, 'minute')}, ${describe(hour, 'hour')}, ${describe(dom, 'day')}, ${describe(month, 'month')}, ${describe(dow, 'weekday')}.`,
  };
}
