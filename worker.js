// DATA4LIB_KEY is configured on Cloudflare.
let libraries;
let expires = 0;

function json(data, status = 200) {
  return Response.json(data, {
    status,
    headers: { 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' },
  });
}

async function query(name, params, key) {
  const url = new URL('https://www.data4library.kr/api/' + name);
  url.search = new URLSearchParams({ ...params, authKey: key, format: 'json' });
  const response = await fetch(url, { signal: AbortSignal.timeout(10000) });
  if (!response.ok) throw new Error();
  const { response: body } = await response.json();
  if (!body || body.error) throw new Error();
  return body;
}

async function getLibraries(key) {
  if (libraries && Date.now() < expires) return libraries;
  const params = { region: '11', dtl_region: '11030', pageSize: '50' };
  const body = await query('libSrch', params, key);
  // The entire Yongsan district must fit in this request.
  if (!Array.isArray(body.libs) || !body.libs.length || Number(body.numFound) > body.libs.length) throw new Error();
  const list = body.libs.map(({ lib }) => ({ code: lib.libCode, name: lib.libName }));
  if (list.some(lib => !lib.code || !lib.name)) throw new Error();
  libraries = list;
  expires = Date.now() + 3600000;
  return libraries;
}

export default {
  async fetch(request, env) {
    if (request.method === 'OPTIONS') return json(null);
    const params = new URL(request.url).searchParams;
    const isbn = params.get('isbn');
    if (!params.has('debug') && !/^97[89]\d{10}$/.test(isbn || '')) return json({ error: 'Invalid ISBN-13' }, 400);
    if (!env.DATA4LIB_KEY) return json({ error: 'Service unavailable' }, 503);
    try {
      const libs = await getLibraries(env.DATA4LIB_KEY);
      if (params.has('debug')) return json({ count: libs.length, libraries: libs });
      const checks = await Promise.all(libs.map(async lib => {
        try {
          const { result } = await query('bookExist', { isbn13: isbn, libCode: lib.code }, env.DATA4LIB_KEY);
          if (result?.hasBook === 'N') return { ...lib, status: 'not-held' };
          if (result?.hasBook !== 'Y') throw new Error();
          const flag = result.loanAvailable;
          return { ...lib, hasBook: true, loanAvailable: flag === 'Y' ? true : flag === 'N' ? false : null,
            status: flag === 'Y' ? 'available' : flag === 'N' ? 'unavailable' : 'unknown' };
        } catch {
          return { ...lib, status: 'failed' };
        }
      }));
      const failedCount = checks.filter(r => r.status === 'failed').length;
      if (checks.length === failedCount) return json({ error: 'Library lookup failed' }, 502);
      return json({ isbn, results: checks.filter(r => r.hasBook), failedCount, coverageComplete: failedCount === 0 });
    } catch {
      return json({ error: 'Library service unavailable' }, 502);
    }
  },
};
