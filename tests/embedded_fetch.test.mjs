import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import test from 'node:test';
import vm from 'node:vm';

const source = await readFile(new URL('../ui/embedded-fetch.js', import.meta.url), 'utf8');

function install(fetch) {
  const window = {fetch};
  vm.runInNewContext(source, {
    window, Request, URL, location: {href: 'identitytheft://app/'},
    TextDecoder, DataView, Uint8Array, Response,
  });
  return window.fetch;
}

test('embedded API replies restore their HTTP status and headers', async () => {
  const body = new TextEncoder().encode('{"error":"missing"}');
  const metadata = new TextEncoder().encode(JSON.stringify({
    status: 404,
    headers: [['Content-Type', 'application/json'], ['X-Test', 'embedded']],
  }));
  const bytes = new Uint8Array(8 + metadata.length + body.length);
  bytes.set([73, 84, 82, 49]);
  new DataView(bytes.buffer).setUint32(4, metadata.length);
  bytes.set(metadata, 8);
  bytes.set(body, 8 + metadata.length);
  const fetch = install(async () => new Response(bytes));

  const response = await fetch('/api/example');
  assert.equal(response.status, 404);
  assert.equal(response.headers.get('x-test'), 'embedded');
  assert.equal(await response.text(), '{"error":"missing"}');
});

test('non-API and external requests pass through unchanged', async () => {
  let calls = 0;
  let options;
  const original = new Response('static');
  const fetch = install(async (_input, init) => { calls++; options = init; return original; });

  assert.equal(await fetch('/styles.css'), original);
  assert.equal(await fetch('https://example.com/data'), original);
  assert.equal(calls, 2);
  assert.equal(options, undefined);
  const api = install(async (_input, init) => { options = init; return new Response('plain'); });
  await api('/api/state');
  assert.equal(options.cache, 'no-store');
});
