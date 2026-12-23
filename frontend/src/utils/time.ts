/**
 * Wall-clock ISO-8601 parser that preserves capture-local time regardless of
 * the viewer's browser timezone.
 */

export interface WallClockParts {
  dateYMD: string;
  timeHHMM: string;
  timeHHMMSS: string;
  offsetStr: string;
  offsetLabel: string;
  displayFull: string;
  epochMs: number;
}

const ISO_WALL_RE =
  /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})(?::(\d{2}))?(?:\.\d+)?(Z|[+-]\d{2}:\d{2})?/;

function offsetToLabel(offset: string): string {
  if (!offset || offset === 'Z') return offset === 'Z' ? 'UTC' : '';
  if (offset === '+05:30') return 'IST (+05:30)';
  return `UTC${offset}`;
}

export function parseEvidenceWallClock(
  isoOrDate: string | null | undefined,
  fallbackOffset: string = '+05:30'
): WallClockParts | null {
  if (!isoOrDate) return null;
  const trimmed = isoOrDate.trim();
  const m = ISO_WALL_RE.exec(trimmed);
  if (m) {
    const dateYMD = m[1];
    const timeHHMM = m[2];
    const sec = m[3] || '00';
    const offsetStr = m[4] || fallbackOffset;
    const offsetLabel = offsetToLabel(offsetStr);
    const parsedEpoch = Date.parse(`${dateYMD}T${timeHHMM}:${sec}${offsetStr}`);
    return {
      dateYMD,
      timeHHMM,
      timeHHMMSS: `${timeHHMM}:${sec}`,
      offsetStr,
      offsetLabel,
      displayFull: offsetLabel ? `${timeHHMM} ${offsetLabel}` : timeHHMM,
      epochMs: Number.isNaN(parsedEpoch) ? 0 : parsedEpoch,
    };
  }
  return null;
}

export function parseSlipWallClock(
  dateStr: string | null | undefined,
  timeStr: string | null | undefined,
  caseOffset: string = '+05:30'
): WallClockParts | null {
  if (!dateStr) return null;
  const hhmm = timeStr && /^\d{2}:\d{2}/.test(timeStr) ? timeStr.slice(0, 5) : '00:00';
  return parseEvidenceWallClock(`${dateStr}T${hhmm}:00${caseOffset}`, caseOffset);
}

export function extractCaseTimezoneOffset(evidence: Array<{ exif?: { taken_local?: string | null } | null }>): string {
  for (const ev of evidence) {
    const t = ev.exif?.taken_local;
    if (t) {
      const m = ISO_WALL_RE.exec(t.trim());
      if (m && m[4]) return m[4];
    }
  }
  return '+05:30';
}
