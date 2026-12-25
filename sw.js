// 서비스 워커: 네트워크 우선, 실패하면 캐시로 오프라인 폴백.
// 홈 화면 설치(PWA)를 위해 필요합니다. 버전을 올리면 옛 캐시가 정리됩니다.
const CACHE = 'mini4wd-map-v70';
const CORE = ['./', 'index.html', 'terms.html', 'privacy.html', 'backend-config.js', 'manifest.webmanifest',
  'favicon.svg', 'icon-maskable.svg', 'apple-touch-icon.svg', 'icon-192.svg', 'icon-512.svg', 'kaboom-logo-header.svg', 'og-v2.svg',
  'vendor/leaflet/leaflet.js', 'vendor/leaflet/leaflet.css', 'vendor/geo/world.json'];

self.addEventListener('install', e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(CORE)).then(() => self.skipWaiting()));
});
self.addEventListener('activate', e => {
  e.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});
self.addEventListener('fetch', e => {
  const url = new URL(e.request.url);
  if (e.request.method !== 'GET' || url.origin !== self.location.origin) return; // 서버 API는 캐시하지 않음
  e.respondWith(
    fetch(e.request).then(res => {
      const copy = res.clone();
      caches.open(CACHE).then(c => c.put(e.request, copy));
      return res;
    }).catch(() => caches.match(e.request).then(hit => hit || caches.match('index.html')))
  );
});
