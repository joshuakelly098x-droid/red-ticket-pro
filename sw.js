const CACHE='red-ticket-pro-v17';
const ASSETS=['./','./index.html','./manifest.webmanifest','./icon.svg'];
const OPTIONAL=['./icon-180.png','./icon-512.png'];
self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS.map(url=>new Request(url,{cache:'reload'}))).then(()=>Promise.allSettled(OPTIONAL.map(url=>cache.add(url))))).then(()=>self.skipWaiting())));
self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',event=>{
  const req=event.request;
  if(req.method!=='GET'||new URL(req.url).origin!==location.origin)return;
  if(new URL(req.url).pathname.startsWith('/api/'))return; // live data: never cache
  if(req.mode==='navigate'){
    // Always ask the server, so a new version shows straight away.
    event.respondWith(fetch(req.url,{cache:'no-cache'}).then(response=>{
      if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put('./index.html',copy));}
      return response;
    }).catch(()=>caches.match('./index.html')));
    return;
  }
  if(new URL(req.url).pathname.endsWith('/fixtures.json')){
    event.respondWith(fetch(req).then(response=>{
      if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put('./fixtures.json',copy));}
      return response;
    }).catch(()=>caches.match('./fixtures.json').then(c=>c||Response.error())));
    return;
  }
  event.respondWith(caches.match(req).then(cached=>cached||fetch(req).then(response=>{
    if(response.ok){const copy=response.clone();caches.open(CACHE).then(cache=>cache.put(req,copy));}
    return response;
  })));
});