// A local offline copy. Writes and provider requests are never replayed or cached.
const CACHE = "powerwise-v4";
const ASSETS = [
  "/",
  "/index.html",
  "/favicon.svg",
  "/studio.css",
  "/planner.css",
  "/player.js",
  "/household.js",
  "/home-view.js",
  "/people.js",
  "/planner-ui.js",
  "/journey.js",
  "/app.js",
];
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(ASSETS))
      .then(() => self.skipWaiting()),
  );
});
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((k) => k.startsWith("powerwise-") && k !== CACHE)
            .map((k) => caches.delete(k)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});
self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin)
    return;
  const api =
    url.pathname === "/api/library" || /^\/api\/runs\/\d+$/.test(url.pathname);
  if (!api && !ASSETS.includes(url.pathname)) return;
  event.respondWith(
    (async () => {
      try {
        const response = await fetch(event.request);
        if (response.ok) {
          const cache = await caches.open(CACHE);
          await cache.put(event.request, response.clone());
        }
        return response;
      } catch (error) {
        const saved = await caches.match(event.request);
        if (!saved) throw error;
        if (!api) return saved;
        const headers = new Headers(saved.headers);
        headers.set("X-PowerWise-Offline", "1");
        return new Response(await saved.arrayBuffer(), {
          headers,
          status: 200,
        });
      }
    })(),
  );
});
