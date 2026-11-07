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
  return hasContent || hasStructured ? 'evidence' : 'empty';
}
