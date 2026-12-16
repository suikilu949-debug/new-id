// Identity Theft - GNU GPL v3; see LICENSE and NOTICE.
// Restore API status codes and headers carried through the embedded URL scheme.
(() => {
  const nativeFetch = window.fetch.bind(window);
  const MAGIC = [73, 84, 82, 49];
  window.fetch = async (input, init) => {
    let url;
    try {
      url = new URL(input instanceof Request ? input.url : input, location.href);
    } catch {
      return nativeFetch(input, init);
    }
    if (url.protocol !== 'identitytheft:' || !url.pathname.startsWith('/api/')) {
      return nativeFetch(input, init);
    }
    const response = await nativeFetch(input, {...init, cache: 'no-store'});
    const bytes = await response.clone().arrayBuffer();
    const view = new DataView(bytes);
    if (bytes.byteLength < 8 || MAGIC.some((value, index) => view.getUint8(index) !== value)) {
      return response;
    }
    const length = view.getUint32(4);
    if (length > bytes.byteLength - 8) {
      throw new TypeError('Invalid embedded API response');
    }
    const metadata = JSON.parse(new TextDecoder().decode(new Uint8Array(bytes, 8, length)));
    if (!Number.isInteger(metadata.status) || metadata.status < 200 || metadata.status > 599) {
      throw new TypeError('Invalid embedded API status');
    }
    return new Response(bytes.slice(8 + length), {
      status: metadata.status,
      headers: metadata.headers,
    });
  };
})();
