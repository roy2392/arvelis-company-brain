import test from 'node:test';
import assert from 'node:assert/strict';
import { parseCsv, classifyResult } from './evidence-data.mjs';

test('quoted commas, LF/CRLF, doubled quotes, and literal newlines survive', () => {
  assert.deepEqual(parseCsv('"field,one",second\r\n"line1\r\nline2","say ""hi"""\nplain,"line3\nline4"\r\n'), {
    headers: ['field,one', 'second'],
    rows: [['line1\r\nline2', 'say "hi"'], ['plain', 'line3\nline4']],
  });
});

test('headers, duplicate names, empty cells and scalar-looking values remain strings', () => {
  assert.deepEqual(parseCsv('UpdatedAt,UpdatedAt,, flag \n001,2026-01-02,,false\n,,null,\n'), {
    headers: ['UpdatedAt', 'UpdatedAt', '', ' flag '],
    rows: [['001', '2026-01-02', '', 'false'], ['', '', 'null', '']],
  });
});

test('XSS-looking and spreadsheet-formula values stay literal opaque strings', () => {
  const text = '<img src=x onerror=alert(1)>,=1+1\n<script>alert(1)</script>,javascript:alert(1)';
  assert.deepEqual(parseCsv(text), {
    headers: ['<img src=x onerror=alert(1)>', '=1+1'],
    rows: [['<script>alert(1)</script>', 'javascript:alert(1)']],
  });
});

test('only the initial header BOM is stripped, including before a quoted header', () => {
  assert.deepEqual(parseCsv('\uFEFF"UpdatedAt",\uFEFFother\n\uFEFFvalue,"\uFEFFliteral"'), {
    headers: ['UpdatedAt', '\uFEFFother'], rows: [['\uFEFFvalue', '\uFEFFliteral']],
  });
});

test('empty, header-only, blank records and trailing separators are not conflated', () => {
  assert.deepEqual(parseCsv(''), { headers: [], rows: [] });
  assert.deepEqual(parseCsv('\uFEFF'), { headers: [], rows: [] });
  assert.deepEqual(parseCsv('a,b\n'), { headers: ['a', 'b'], rows: [] });
  assert.deepEqual(parseCsv('a\n\n'), { headers: ['a'], rows: [['']] });
  assert.deepEqual(parseCsv(',\n,'), { headers: ['', ''], rows: [['', '']] });
  assert.deepEqual(parseCsv('""'), { headers: [''], rows: [] });
});

test('quote misuse, bare CR, unterminated quotes and ragged rows reject completely', () => {
  for (const text of ['a\nb"c', 'a\n"b"c', 'a\n "b"', 'a\n"b" ', 'a\n"b',
    'a\rb', 'a,b\n1', 'a\n1,2']) {
    assert.throws(() => parseCsv(text), (error) => error instanceof Error
      && /^csv_(invalid_quote|invalid_line_ending|unterminated_quote|inconsistent_columns)$/.test(error.message));
  }
  assert.deepEqual(parseCsv('a,b\n1,2\n'), { headers: ['a', 'b'], rows: [['1', '2']] });
});

test('UTF-8 byte limit counts BOM and multibyte characters exactly', () => {
  assert.deepEqual(parseCsv('a\né', { maxBytes: 4 }), { headers: ['a'], rows: [['é']] });
  assert.throws(() => parseCsv('a\né', { maxBytes: 3 }), { message: 'csv_byte_limit' });
  assert.throws(() => parseCsv('\uFEFFa', { maxBytes: 3 }), { message: 'csv_byte_limit' });
  assert.throws(() => parseCsv('a\n😀', { maxBytes: 5 }), { message: 'csv_byte_limit' });
  assert.deepEqual(parseCsv('', { maxBytes: 0 }), { headers: [], rows: [] });
});

test('row and column limits count complete records, not quoted physical lines', () => {
  assert.deepEqual(parseCsv('a\n"1\n2"', { maxRows: 1, maxColumns: 1 }), {
    headers: ['a'], rows: [['1\n2']],
  });
  assert.deepEqual(parseCsv('a', { maxRows: 0 }), { headers: ['a'], rows: [] });
  assert.throws(() => parseCsv('a\n1', { maxRows: 0 }), { message: 'csv_row_limit' });
  assert.throws(() => parseCsv('a\n1\n2', { maxRows: 1 }), { message: 'csv_row_limit' });
  assert.throws(() => parseCsv('a,b', { maxColumns: 1 }), { message: 'csv_column_limit' });
  assert.throws(() => parseCsv('a\n1,2', { maxColumns: 1 }), { message: 'csv_column_limit' });
});

test('invalid argument types and limits have fixed errors without input contents', () => {
  for (const text of [null, 1, {}, []]) {
    assert.throws(() => parseCsv(text), { message: 'csv_invalid_input' });
  }
  for (const options of [{ maxRows: -1 }, { maxRows: 1.5 }, { maxColumns: 0 },
    { maxBytes: Infinity }, { maxBytes: '10' }, { maxRows: NaN },
    { maxColumns: Number.MAX_SAFE_INTEGER + 1 }]) {
    assert.throws(() => parseCsv('private-content', options), { message: 'csv_invalid_limits' });
  }
  assert.throws(() => parseCsv('private-content"'), { message: 'csv_invalid_quote' });
});

const text = (value) => ({ type: 'text', text: typeof value === 'string' ? value : JSON.stringify(value) });
const pending = { status: 'running', queryId: 'test-query', nextAction: 'Call get_query_result' };

test('isError overrides pending and evidence content', () => {
  assert.equal(classifyResult({ isError: true, content: [text(pending)] }), 'error');
  assert.equal(classifyResult({ isError: true, structuredContent: { rows: [] } }), 'error');
});

test('only the first text block with the complete pending shape is running', () => {
  assert.equal(classifyResult({ content: [text(pending)] }), 'running');
  for (const value of [{ status: 'running' }, { ...pending, nextAction: null },
    { ...pending, queryId: '' }, { ...pending, status: 'completed' }, [pending]]) {
    assert.equal(classifyResult({ content: [text(value)] }), 'evidence');
  }
  assert.equal(classifyResult({ content: [text('explanation'), text(pending)] }), 'evidence');
  assert.equal(classifyResult({ content: [], structuredContent: pending }), 'evidence');
  assert.equal(classifyResult({ content: [text('running')] }), 'evidence');
});

test('returned evidence is detected without rewriting it or reading external resources', () => {
  const result = { content: [text('<script>literal</script>'), {
    type: 'resource', resource: { mimeType: 'text/csv', text: 'UpdatedAt\n001' },
  }], structuredContent: { UpdatedAt: '001' } };
  const before = JSON.stringify(result);
  assert.equal(classifyResult(result), 'evidence');
  assert.equal(JSON.stringify(result), before);
  assert.equal(classifyResult({ content: [{ type: 'resource_link', uri: 'https://example.invalid/data' }] }), 'evidence');
  assert.equal(classifyResult({ content: [{ type: 'resource', resource: { blob: 'YQ==' } }] }), 'evidence');
  assert.equal(classifyResult({ structuredContent: { rows: [] } }), 'evidence');
});

test('missing and truly empty content classify as empty', () => {
  for (const value of [null, undefined, [], 'text', {}, { content: [] },
    { content: [null, text(''), { type: 'resource', resource: { text: '' } }] },
    { structuredContent: {} }, { structuredContent: [] }]) {
    assert.equal(classifyResult(value), 'empty');
  }
});
