/** Parse bounded CSV into positional strings; never infer field meanings or types. */
export function parseCsv(text, {
  maxBytes = 1048576,
  maxRows = 10000,
  maxColumns = 256,
} = {}) {
  const fail = (code) => { throw new Error(code); };
  if (typeof text !== 'string') fail('csv_invalid_input');
  if (!Number.isSafeInteger(maxBytes) || maxBytes < 0
      || !Number.isSafeInteger(maxRows) || maxRows < 0
      || !Number.isSafeInteger(maxColumns) || maxColumns < 1) {
    fail('csv_invalid_limits');
  }
  // UTF-8 bytes, including a leading BOM, count toward the input budget.
  if (text.length > maxBytes || new TextEncoder().encode(text).byteLength > maxBytes) {
    fail('csv_byte_limit');
  }
  // Only the encoding marker at the very start is removed, including before a
  // quoted first header. BOM characters in later headers/values stay literal.
  if (text.startsWith('\uFEFF')) text = text.slice(1);
  if (text === '') return { headers: [], rows: [] };

  let headers = null;
  const rows = [];
  let row = [];
  let field = '';
  let state = 'start';
  let recordStarted = false;

  function endField() {
    if (row.length >= maxColumns) fail('csv_column_limit');
    row.push(field);
    field = '';
    state = 'start';
  }

  function endRecord() {
    endField();
    if (headers === null) {
      headers = row;
    } else {
      if (row.length !== headers.length) fail('csv_inconsistent_columns');
      // maxRows counts data records, not the header.
      if (rows.length >= maxRows) fail('csv_row_limit');
      rows.push(row);
    }
    row = [];
    recordStarted = false;
  }

  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (state === 'quoted') {
      if (char === '"') {
        if (text[i + 1] === '"') {
          field += '"';
          i += 1;
        } else {
          state = 'afterQuote';
        }
      } else {
        field += char;
      }
      continue;
    }

    if (char === ',') {
      endField();
      recordStarted = true;
    } else if (char === '\n' || char === '\r') {
      if (char === '\r') {
        if (text[i + 1] !== '\n') fail('csv_invalid_line_ending');
        i += 1;
      }
      endRecord();
    } else if (state === 'afterQuote') {
      fail('csv_invalid_quote');
    } else if (char === '"') {
      if (state !== 'start') fail('csv_invalid_quote');
      state = 'quoted';
      recordStarted = true;
    } else {
      field += char;
      state = 'unquoted';
      recordStarted = true;
    }
  }

  if (state === 'quoted') fail('csv_unterminated_quote');
  // A final record terminator does not invent an additional empty record.
  if (recordStarted) endRecord();
  return { headers, rows };
}

const EVIDENCE_META_KEY = 'company-brain/evidence-v1';
const record = (value) => value !== null && typeof value === 'object' && !Array.isArray(value);

function embeddedResource(block) {
  if (!record(block) || block.type !== 'resource' || !record(block.resource)) return false;
  const resource = block.resource;
  if (typeof resource.uri !== 'string' || !resource.uri) return false;
  try { new URL(resource.uri); } catch { return false; }
  if (resource.mimeType !== undefined && typeof resource.mimeType !== 'string') return false;
  return typeof resource.text === 'string' || typeof resource.blob === 'string';
}

/** Prefer original typed blocks; never reconstruct a resource from plain text. */
export function resourcesForView(payload) {
  const original = Array.isArray(payload?.content) ? payload.content.filter(embeddedResource) : [];
  if (original.length) return original;
  if (payload?.isError === true || !record(payload?._meta)) return [];
  const envelope = payload._meta[EVIDENCE_META_KEY];
  if (!record(envelope) || envelope.version !== 1 || !Array.isArray(envelope.resources)
      || !envelope.resources.every(embeddedResource)) return [];
  return envelope.resources.slice();
}

/** Omit only exact attachment-text duplicates; preserve every other text block. */
export function textForView(payload, resources = resourcesForView(payload)) {
  const resourceTexts = new Set(resources.map((block) => block.resource.text)
    .filter((value) => typeof value === 'string'));
  return (Array.isArray(payload?.content) ? payload.content : []).filter((block) =>
    block?.type === 'text' && typeof block.text === 'string' && block.text.trim()
    && !resourceTexts.has(block.text));
}

/** Classify an MCP CallToolResult without interpreting its business data. */
export function classifyResult(payload) {
  if (!payload || typeof payload !== 'object' || Array.isArray(payload)) return 'empty';
  if (payload.isError === true) return 'error';
  const content = Array.isArray(payload.content) ? payload.content : [];
  const first = content[0];
  if (first?.type === 'text' && typeof first.text === 'string') {
    try {
      const pending = JSON.parse(first.text);
      if (pending && !Array.isArray(pending) && pending.status === 'running'
          && typeof pending.queryId === 'string' && pending.queryId.length > 0
          && typeof pending.nextAction === 'string' && pending.nextAction.length > 0) {
        return 'running';
      }
    } catch {
      // Ordinary explanations are text, not malformed pending results.
    }
  }
  const nonempty = (value) => typeof value === 'string' && value.length > 0;
  const hasContent = content.some((item) => {
    if (!item || typeof item !== 'object') return false;
    if (item.type === 'text') return nonempty(item.text);
    if (item.type === 'resource') {
      return nonempty(item.resource?.text) || nonempty(item.resource?.blob);
    }
    if (item.type === 'resource_link') return nonempty(item.uri);
    if (item.type === 'image' || item.type === 'audio') return nonempty(item.data);
    return false;
  });
  const structured = payload.structuredContent;
  const hasStructured = structured !== null && typeof structured === 'object'
    && Object.keys(structured).length > 0;
  const hasEnvelopeContent = resourcesForView(payload).some((block) =>
    nonempty(block.resource.text) || nonempty(block.resource.blob));
  return hasContent || hasStructured || hasEnvelopeContent ? 'evidence' : 'empty';
}
