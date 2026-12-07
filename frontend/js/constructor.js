(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
  if (root) root.SubConstructor = api;
})(typeof window !== 'undefined' ? window : typeof globalThis !== 'undefined' ? globalThis : this, function () {
  'use strict';

  var FALLBACK_BASE = 'https://imsudoer.github.io/vpn-hub';

  var FORMATS = [
    {
      id: 'base64',
      label: 'Base64',
      hint: 'Standard subscription - v2rayNG, Streisand, NekoBox, Happ, v2rayN',
    },
    {
      id: 'raw',
      label: 'Raw list',
      hint: 'Plain-text URI list - for scripts and manual imports',
    },
    {
      id: 'singbox',
      label: 'Sing-box',
      hint: 'Complete sing-box JSON config with an AUTO-SELECT urltest group',
    },
    {
      id: 'clash',
      label: 'Clash',
      hint: 'Config for Clash Verge, Mihomo, Clash.Meta, Clash for Android, Stash',
    },
  ];

  var ROUTED_FORMATS = ['singbox', 'clash'];

  var PROTOCOL_ORDER = ['vless', 'trojan', 'hysteria2', 'ss', 'vmess', 'tuic', 'socks5', 'socks4', 'http', 'https'];

  var PING_ANY = 1000;

  function getApi() {
    var g = typeof window !== 'undefined' ? window : globalThis;
    return g.VpnApi || null;
  }

  function orderedProtocols(protocols) {
    return PROTOCOL_ORDER.filter(function (p) { return protocols.indexOf(p) !== -1; });
  }

  function formatRootFile(format, bypassRu) {
    if (format === 'raw') return 'raw.txt';
    if (format === 'singbox') return bypassRu ? 'singbox-bypass-ru.json' : 'singbox.json';
    if (format === 'clash') return bypassRu ? 'clash-bypass-ru.yaml' : 'clash.yaml';
    return 'sub.txt';
  }

  function formatShardSuffix(format, bypassRu) {
    if (format === 'raw') return '-raw.txt';
    if (format === 'singbox') return bypassRu ? '-bypass-ru.json' : '.json';
    if (format === 'clash') return bypassRu ? '-bypass-ru.yaml' : '.yaml';
    return '.txt';
  }

  function resolveStaticEndpoint(filters) {
    var api = getApi();
    var base = api ? api.API_BASE : FALLBACK_BASE;
    var f = filters || {};
    var fmt = f.format || 'base64';
    var bypass = Boolean(f.bypassRu) && ROUTED_FORMATS.indexOf(fmt) !== -1;
    var countries = Array.isArray(f.countries) ? f.countries : [];
    var protocols = Array.isArray(f.protocols) ? f.protocols : [];
    var dpi = f.dpi || '';
    var hasCustomRange = (f.maxPing > 0 && f.maxPing < PING_ANY) || (f.minSpeed > 0) || (f.limit > 0) || Boolean(f.search && f.search.trim());

    var path = '/' + formatRootFile(fmt, bypass);
    var exact = true;

    if (countries.length === 1) {
      path = '/country/' + countries[0] + formatShardSuffix(fmt, bypass);
      if (protocols.length > 0 || dpi || f.proxies || f.limit === -1 || hasCustomRange) exact = false;
    } else if (dpi === 'reality' || dpi === 'high') {
      path = '/dpi/' + dpi + formatShardSuffix(fmt, bypass);
      if (countries.length > 0 || protocols.length > 0 || f.proxies || f.limit === -1 || hasCustomRange) exact = false;
    } else if (protocols.length === 1) {
      path = '/proto/' + protocols[0] + formatShardSuffix(fmt, bypass);
      if (countries.length > 0 || dpi || f.limit === -1 || hasCustomRange) exact = false;
    } else if (f.proxies) {
      path = '/proxies/' + formatRootFile(fmt, bypass);
      if (countries.length > 0 || protocols.length > 0 || f.limit === -1 || hasCustomRange) exact = false;
    } else if (f.limit === -1) {
      path = '/all/' + formatRootFile(fmt, bypass);
      if (countries.length > 0 || protocols.length > 0 || hasCustomRange) exact = false;
    } else {
      if (countries.length > 0 || protocols.length > 0 || hasCustomRange) exact = false;
    }

    return {
      path: path,
      url: base + path,
      exact: exact,
      note: exact ? '' : 'Static endpoint: ' + path + ' (extra filters apply to the live table and browser export below)',
    };
  }

  function buildSubscriptionUrl(filters) {
    return resolveStaticEndpoint(filters).url;
  }

  function filtersToHash(filters) {
    var qs = new URLSearchParams();
    if (filters.protocols && filters.protocols.length) {
      qs.set('p', orderedProtocols(filters.protocols).join(','));
    }
    if (filters.countries && filters.countries.length) {
      qs.set('c', filters.countries.slice().sort().join(','));
    }
    if (filters.maxPing > 0 && filters.maxPing < PING_ANY) {
      qs.set('max', String(filters.maxPing));
    }
    if (filters.limit > 0) {
      qs.set('l', String(filters.limit));
    } else if (filters.limit === -1) {
      qs.set('l', 'all');
    }
    if (filters.format && filters.format !== 'base64') {
      qs.set('fmt', filters.format);
    }
    if (filters.proxies) qs.set('px', '1');
    if (filters.bypassRu) qs.set('rt', '1');
    if (filters.dpi) qs.set('dpi', filters.dpi);
    if (filters.minSpeed > 0) qs.set('ms', String(filters.minSpeed));
    if (filters.search && filters.search.trim()) {
      qs.set('q', filters.search.trim());
    }
    var sortKey = filters.sortKey || 'rtt';
    var sortDir = filters.sortDir || 'asc';
    if (sortKey !== 'rtt' || sortDir !== 'asc') {
      qs.set('sort', sortKey + (sortDir === 'desc' ? ':desc' : ''));
    }
    var query = qs.toString().replace(/%2C/g, ',');
    return query ? '#' + query : '';
  }

  function filtersFromHash(hash) {
    var raw = String(hash || '').replace(/^#/, '');
    if (!raw) return null;

    var qs;
    try {
      qs = new URLSearchParams(raw);
    } catch (e) {
      return null;
    }

    var patch = {};
    var has = false;

    function list(key) {
      var value = qs.get(key);
      if (value == null) return [];
      return value.split(',').map(function (s) { return s.trim().toLowerCase(); }).filter(Boolean);
    }

    if (qs.has('p')) { patch.protocols = list('p'); has = true; }
    if (qs.has('c')) { patch.countries = list('c'); has = true; }
    if (qs.has('max')) { patch.maxPing = Number(qs.get('max')); has = true; }
    if (qs.has('l')) { patch.limit = qs.get('l') === 'all' ? -1 : Number(qs.get('l')); has = true; }
    if (qs.has('fmt')) { patch.format = String(qs.get('fmt')).toLowerCase(); has = true; }
    if (qs.has('px')) { patch.proxies = qs.get('px') === '1'; has = true; }
    if (qs.has('rt')) { patch.bypassRu = qs.get('rt') === '1'; has = true; }
    if (qs.has('dpi')) { patch.dpi = String(qs.get('dpi')).toLowerCase(); has = true; }
    if (qs.has('ms')) { patch.minSpeed = Number(qs.get('ms')); has = true; }
    if (qs.has('q')) { patch.search = String(qs.get('q')); has = true; }
    if (qs.has('sort')) {
      var parts = String(qs.get('sort')).split(':');
      patch.sortKey = parts[0];
      patch.sortDir = parts[1] === 'desc' ? 'desc' : 'asc';
      has = true;
    }
    return has ? patch : null;
  }

  return {
    FORMATS: FORMATS,
    PROTOCOL_ORDER: PROTOCOL_ORDER,
    ROUTED_FORMATS: ROUTED_FORMATS,
    PING_ANY: PING_ANY,
    resolveStaticEndpoint: resolveStaticEndpoint,
    buildSubscriptionUrl: buildSubscriptionUrl,
    filtersToHash: filtersToHash,
    filtersFromHash: filtersFromHash,
  };
});
