// Service worker: cacheia apenas os arquivos estáticos (ícones, manifesto).
// Dados do sistema (estoque, preços, propostas) NUNCA são guardados: sempre vêm do servidor.
const CACHE = "crm-estatico-v1";
const ESTATICOS = [
  "/static/crm/manifest.webmanifest",
  "/static/crm/icons/icon-192.png",
  "/static/crm/icons/icon-512.png",
  "/static/crm/icons/apple-touch-icon.png"
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(caches.open(CACHE).then((c) => c.addAll(ESTATICOS)));
  self.skipWaiting();
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(caches.keys().then((nomes) =>
    Promise.all(nomes.filter((n) => n !== CACHE).map((n) => caches.delete(n)))));
  self.clients.claim();
});

self.addEventListener("fetch", (evento) => {
  const url = new URL(evento.request.url);
  if (evento.request.method !== "GET" || !url.pathname.startsWith("/static/crm/")) {
    return; // o restante passa direto para a rede
  }
  evento.respondWith(caches.match(evento.request).then((r) => r || fetch(evento.request)));
});
