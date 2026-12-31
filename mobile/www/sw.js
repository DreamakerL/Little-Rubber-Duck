const CACHE_NAME = "duck-pwa-v6";

const WARDROBE_LAYERS = [
  "coat_black",
  "coat_black_happy",
  "coat_black_quack",
  "coat_white",
  "coat_white_happy",
  "coat_white_quack",
  "coat_yellow",
  "coat_yellow_happy",
  "coat_yellow_quack",
  "face_blush",
  "face_glasses",
  "face_pixel_shades",
  "face_sunglasses",
  "head_beanie",
  "head_crown",
  "head_halo",
  "head_sprout",
  "neck_bell",
  "neck_bowtie",
  "neck_scarf",
  "neck_tie",
];

const PRECACHE_ASSETS = [
  "./",
  "./index.html",
  "./manifest.json",
  "./css/app.css",
  "./js/app.js",
  "./js/quack.js",
  "./js/overlay.js",
  "./js/duck_brain.js",
  "./js/ai_client.js",
  "./js/wardrobe.js",
  "./data/corpus.json",
  "./assets/icon-192.png",
  "./assets/icon-512.png",
  "./assets/chime.wav",
  "./assets/chime_done.wav",
  "./assets/quack.wav",
  "./assets/pomodoro_start.wav",
  ...WARDROBE_LAYERS.map((name) => `./assets/wardrobe/png/${name}.png`),
  ...WARDROBE_LAYERS.map((name) => `./assets/wardrobe/gif_sheets/${name}_sheet.png`),
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_ASSETS))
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
            .filter((key) => key !== CACHE_NAME)
            .map((key) => caches.delete(key)),
        ),
      )
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") {
    return;
  }

  let requestUrl;
  try {
    requestUrl = new URL(request.url);
  } catch {
    return;
  }

  if (requestUrl.origin !== self.location.origin) {
    return;
  }

  event.respondWith(
    caches.match(request).then((cached) => {
      if (cached) {
        return cached;
      }
      return fetch(request)
        .then((response) => {
          if (response && response.ok && response.type === "basic") {
            const copy = response.clone();
            caches
              .open(CACHE_NAME)
              .then((cache) => cache.put(request, copy))
              .catch(() => {});
          }
          return response;
        })
        .catch(() => {
          if (request.mode === "navigate") {
            return caches.match("./index.html");
          }
          return new Response("Offline", { status: 503, statusText: "Offline" });
        });
    }),
  );
});
