const CACHE='red-ticket-pro-v23';
const ASSETS=['./','./index.html','./manifest.webmanifest'];
// Cached if present; a missing icon must not stop the worker installing.
const OPTIONAL=['./icon-red-180.png','./icon-red-512.png','./logo-white.svg'];

self.addEventListener('install',event=>event.waitUntil(caches.open(CACHE).then(cache=>cache.addAll(ASSETS.map(url=>new Request(url,{cache:'reload'}))).then(()=>Promise.allSettled(OPTIONAL.map(url=>cache.add(url))))).then(()=>self.skipWaiting())));

self.addEventListener('activate',event=>event.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(key=>key!==CACHE).map(key=>caches.delete(key)))).then(()=>self.clients.claim())));

// Save a copy, keeping the worker alive until the write finishes.
function save(event,key,response){
  if(!response.ok)return;
  const copy=response.clone();
  event.waitUntil(caches.open(CACHE).then(cache=>cache.put(key,copy)));
}

self.addEventListener('fetch',event=>{
  const req=event.request;
  const url=new URL(req.url);
  if(req.method!=='GET'||url.origin!==location.origin)return;
  // Live data: always go to the network, never cache.
  if(url.pathname.includes('/api/'))return;
  if(req.mode==='navigate'){
    const home=new URL('./',self.location).pathname;
    const isHome=url.pathname===home||url.pathname===home+'index.html';
    // Always ask the server, so a new version shows straight away.
    event.respondWith(fetch(req.url,{cache:'no-cache'}).then(response=>{
      if(isHome)save(event,'./index.html',response);
      return response;
    }).catch(()=>caches.match('./index.html').then(c=>c||Response.error())));
    return;
  }
  if(url.pathname.endsWith('/fixtures.json')){
    event.respondWith(fetch(req).then(response=>{
      save(event,'./fixtures.json',response);
      return response;
    }).catch(()=>caches.match('./fixtures.json').then(c=>c||Response.error())));
    return;
  }
  event.respondWith(caches.match(req).then(cached=>cached||fetch(req).then(response=>{
    save(event,req,response);
    return response;
  })));
});
