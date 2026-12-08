const CACHE="sv61-shell-v3";
const SHELL=["./","./index.html","./manifest.webmanifest"];
self.addEventListener("install",event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(SHELL)).then(()=>self.skipWaiting())));
self.addEventListener("activate",event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener("fetch",event=>{
 const url=new URL(event.request.url);
 if(url.origin!==location.origin)return;
 if(url.pathname.endsWith("/data.json")){event.respondWith(fetch(event.request,{cache:"no-store"}).catch(()=>caches.match(event.request)));return}
 if(event.request.mode==="navigate"||url.pathname.endsWith("/index.html")){event.respondWith(fetch(event.request,{cache:"no-store"}).then(response=>{if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put("./index.html",copy));}return response;}).catch(()=>caches.match(event.request).then(cached=>cached||caches.match("./index.html"))));return;}
 if(event.request.method==="GET")event.respondWith(caches.match(event.request).then(cached=>cached||fetch(event.request)));
});