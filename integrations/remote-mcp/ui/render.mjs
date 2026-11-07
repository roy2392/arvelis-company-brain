import { parseCsv, classifyResult } from './evidence-data.mjs';

const MAX_TEXT = 1048576;
const TABLE_ROWS = 20;
const container = document.getElementById('evidence');
const status = document.getElementById('status');
const introduction = document.getElementById('introduction');
const demo = document.querySelector('meta[name="company-brain-demo-profile"]')?.content === 'true';
document.getElementById('demo-notice').hidden = !demo;

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function returnedText(parent, text) {
  if (text.length > MAX_TEXT || new TextEncoder().encode(text).byteLength > MAX_TEXT) {
    parent.append(element('p', 'This text exceeds the view limit. The complete content remains in the original tool response.', 'notice'));
    return;
  }
  parent.append(element('pre', text, 'source-text'));
}

function filename(uri, index) {
  try { return decodeURIComponent(new URL(uri).pathname.split('/').pop()) || `Returned file ${index}`; }
  catch { return `Returned file ${index}`; }
}

function showResource(resource, index) {
  const card = element('section', undefined, 'file-card');
  card.append(element('p', 'SOURCE ATTACHMENT', 'eyebrow'), element('h2', filename(resource.uri, index)));
  const text = resource.text;
  if (typeof text !== 'string') {
    card.append(element('p', 'This attachment is available in the original tool response. This view displays text resources only.', 'notice'));
    container.append(card); return;
  }
  const csv = resource.mimeType?.split(';')[0] === 'text/csv' || /\.csv$/i.test(filename(resource.uri, index));
  if (csv) {
    try {
      const { headers, rows } = parseCsv(text);
      card.append(element('p', `${rows.length} returned record${rows.length === 1 ? '' : 's'} · ${headers.length} source fields`, 'file-meta'));
      card.append(element('p', 'Field names and values below are literal. Blank cells are returned empty values, not proof of absence.', 'field-note'));
      if (!rows.length) card.append(element('p', 'No data rows were returned in this attachment. This does not establish that no matching records exist elsewhere.', 'notice'));
      for (const [i, row] of rows.slice(0, TABLE_ROWS).entries()) {
        const record = element('details', undefined, 'record');
        record.open = i === 0;
        record.append(element('summary', `Record ${i + 1}`));
        const table = element('table');
        table.append(element('caption', `Literal source fields for record ${i + 1}`, 'sr-only'));
        const body = element('tbody');
        for (const [column, header] of headers.entries()) {
          const line = element('tr');
          const label = element('th', header);
          label.scope = 'row';
          if (!header) label.setAttribute('aria-label', `Column ${column + 1} has an empty source header`);
          const value = element('td', row[column]);
          if (!row[column]) value.setAttribute('aria-label', 'Returned empty value');
          line.append(label, value); body.append(line);
        }
        table.append(body); record.append(table); card.append(record);
      }
      if (rows.length > TABLE_ROWS) card.append(element('p', `Showing the first ${TABLE_ROWS} of ${rows.length} returned records. The complete CSV is available below.`, 'notice'));
    } catch {
      card.append(element('p', 'A table preview is unavailable because the CSV is malformed or exceeds the view limits. No field names or values have been inferred.', 'notice'));
    }
  }
  const raw = element('details', undefined, 'raw-source');
  raw.append(element('summary', csv ? 'Exact returned CSV text' : 'Exact returned text'));
  returnedText(raw, text); card.append(raw); container.append(card);
}

export function showConnectionFailure(message) {
  container.replaceChildren();
  status.textContent = 'View unavailable'; status.dataset.kind = 'error';
  introduction.textContent = message;
}

export function renderResult(result) {
  container.replaceChildren();
  const kind = classifyResult(result);
  status.dataset.kind = kind;
  status.textContent = { running: 'Query running', error: 'Query failed', evidence: 'Evidence returned', empty: 'No evidence returned' }[kind];
  introduction.textContent = kind === 'running'
    ? 'The query is still running. Claude can check the same query again. No business answer is available yet.'
    : kind === 'error'
      ? 'The tool reported a failure. Do not treat a failed result as a business answer.'
      : 'Inspect the fields returned for this query. An update timestamp does not establish a closure or release date.';
  if (kind === 'running') return;
  const content = Array.isArray(result?.content) ? result.content : [];
  const resources = content.filter(item => item?.type === 'resource' && item.resource && typeof item.resource === 'object');
  resources.forEach((item, index) => showResource(item.resource, index + 1));
  const textBlocks = content.filter(item => item?.type === 'text' && typeof item.text === 'string' && item.text.trim());
  if (textBlocks.length) {
    const section = element('details', undefined, 'explanation');
    section.open = kind === 'error' || !resources.length;
    section.append(element('summary', kind === 'error' ? 'Returned error details' : 'Returned explanation and source notices'));
    if (kind !== 'error') section.append(element('p', 'This is the returned text, shown verbatim. Generated explanations still require review against the source fields.', 'field-note'));
    textBlocks.forEach(block => returnedText(section, block.text)); container.append(section);
  }
  if (result?.structuredContent && Object.keys(result.structuredContent).length) {
    const section = element('details', undefined, 'raw-source');
    section.append(element('summary', 'Returned structured data'));
    returnedText(section, JSON.stringify(result.structuredContent, null, 2)); container.append(section);
  }
  const other = content.filter(item => !['text', 'resource'].includes(item?.type));
  if (other.length) container.append(element('p', `${other.length} additional content item(s) remain available in the original tool response.`, 'notice'));
  if (!content.length && !result?.structuredContent) container.append(element('p', 'No source records were supplied to this view.', 'notice'));
}
