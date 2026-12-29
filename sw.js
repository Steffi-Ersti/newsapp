const C="kurz-informiert-v2",DATEIEN=["./","index.html","figtree.woff2","manifest.webmanifest","icon-192.png"];
self.addEventListener("install",e=>e.waitUntil(caches.open(C).then(c=>c.addAll(DATEIEN)).then(()=>self.skipWaiting())));
self.addEventListener("activate",e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith("kurz-informiert-")&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
// Erst Netz, dann gespeicherter Stand
self.addEventListener("fetch",e=>{
  if(e.request.method!=="GET"||new URL(e.request.url).origin!==location.origin)return;
  e.respondWith(fetch(e.request).then(r=>{if(r.ok){const k=r.clone();e.waitUntil(caches.open(C).then(c=>c.put(e.request,k)))}return r})
    .catch(async()=>{const r=await caches.match(e.request);if(!r)return Response.error();
      if(!e.request.url.includes("news.json"))return r;
      const h=new Headers(r.headers);h.set("x-offline","1");return new Response(await r.blob(),{status:200,headers:h})}));
});
self.addEventListener("push",e=>{let n={};try{n=e.data.json()}catch{}
  e.waitUntil(self.registration.showNotification(n.title||"Neue Meldungen",{body:n.body||"",icon:"icon-192.png",tag:"news",lang:"de"}))});
self.addEventListener("notificationclick",e=>{e.notification.close();
  e.waitUntil(self.clients.matchAll({type:"window",includeUncontrolled:true}).then(c=>{const f=c.find(x=>x.url.startsWith(self.registration.scope));return f?f.focus():self.clients.openWindow("./")}))});
