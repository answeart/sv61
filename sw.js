const CACHE="sv61-shell-v4";
const SHELL=["./","./index.html","./manifest.webmanifest"];

self.addEventListener("install",event=>
  event.waitUntil(
    caches.open(CACHE)
      .then(cache=>cache.addAll(SHELL))
      .then(()=>self.skipWaiting())
  )
);

self.addEventListener("activate",event=>
  event.waitUntil(
    caches.keys()
      .then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key))))
      .then(()=>self.clients.claim())
  )
);

self.addEventListener("fetch",event=>{
  const url=new URL(event.request.url);
  if(url.origin!==location.origin)return;

  if(url.pathname.endsWith("/data.json")){
    const dataCacheKey=new Request(new URL("./data.json",self.registration.scope).href);
    event.respondWith(
      fetch(event.request,{cache:"no-store"})
        .then(async response=>{
          if(!response.ok)throw new Error("HTTP "+response.status);
          const cache=await caches.open(CACHE);
          await cache.put(dataCacheKey,response.clone());
          return response;
        })
        .catch(async()=>{
          const cached=await caches.match(dataCacheKey);
          if(cached)return cached;
          return new Response(
            JSON.stringify({error:"offline",days:[]}),
            {status:503,headers:{"Content-Type":"application/json; charset=utf-8"}}
          );
        })
    );
    return;
  }

  if(event.request.mode==="navigate"||url.pathname.endsWith("/index.html")){
    event.respondWith(
      fetch(event.request,{cache:"no-store"})
        .then(response=>{
          if(response.ok){
            const copy=response.clone();
            caches.open(CACHE).then(cache=>cache.put("./index.html",copy));
          }
          return response;
        })
        .catch(()=>caches.match(event.request).then(cached=>cached||caches.match("./index.html")))
    );
    return;
  }

  if(event.request.method==="GET"){
    event.respondWith(caches.match(event.request).then(cached=>cached||fetch(event.request)));
  }
});
