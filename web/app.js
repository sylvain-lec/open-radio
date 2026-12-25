'use strict';
const $ = id => document.getElementById(id);
const rest=groups.find(g=>g.id==='REST');
const stations=groups.flatMap(group=>group.items.map(([name,url,stream],index)=>({name,url,stream,group,index})));
const extraStations=stations.filter(station=>station.group===rest);
const byName=new Map(stations.map(station=>[station.name,station]));
function stationName(name){
  return typeof name==='string'?name.replace(/^RP /,'Paradise '):name;
}
function readPref(key,fallback){try{return JSON.parse(localStorage.getItem('open-radio:'+key))??fallback}catch{return fallback}}
function writePref(key,value){try{localStorage.setItem('open-radio:'+key,JSON.stringify(value))}catch{}}
let selectionEpoch=0;
let active='', indices=readPref('indices',{}), current={}, overlayTimer, entries=[], editing=null, saving=false, refreshToken=0;
if(!indices || typeof indices!=='object' || Array.isArray(indices)) indices={};
const savedFavorites=readPref('favorites',['Radio Meuh','Worldwide FM','Dublab','Kiosk Radio']);
let favorites=Array.isArray(savedFavorites)?[...new Set(savedFavorites.map(stationName).filter(name=>byName.has(name)))]:[];
let lastFavorite=stationName(readPref('lastFavorite',''));
let tuned=null, shuffleOrigin=null, remaining=[], lastShuffle='', cursor=null, browseList=null, historyPreview=null;
const volumeKnob=$('volumeKnob');
let compact=readPref('layout',10)===8;
const player=$('audio');
const savedVolume=Number(readPref('volume',35));
let playerLevel=Number.isFinite(savedVolume)?Math.max(0,Math.min(100,savedVolume)):35;
let adjustable=true;
try{
  player.volume=0.5;
  adjustable=player.volume===0.5;
}catch{adjustable=false}
let deviceVolume=!adjustable || readPref('deviceVolume',false)===true;
if(adjustable)player.volume=deviceVolume?1:playerLevel/100;
player.muted=readPref('muted',false)===true;
function syncVolumeUI(){
  const device=deviceVolume;
  if(!device){
    playerLevel=Math.round(player.volume*100);
    writePref('volume',playerLevel);
  }
  volumeKnob.setAttribute('aria-pressed',String(player.muted));
  volumeKnob.title=device?'Use device volume buttons. Press to mute or unmute.':'Turn to adjust volume. Press to mute or unmute.';
  if(compact){
    volumeKnob.title+=' Hold to save.';
  }
  volumeKnob.setAttribute('aria-label',compact?'Mute player or hold to save':'Mute player');
  volumeKnob.style.setProperty('--turn',device?'0deg':(playerLevel*2.7-135)+'deg');
  $('volumeSettings').textContent=player.muted?'Muted':device?'Device':'Volume';
  writePref('muted',player.muted);
}
syncVolumeUI();
function safeLink(value){try{const u=new URL(value);return ['http:','https:'].includes(u.protocol)&&!u.username&&!u.password?u.href:''}catch{return ''}}
function selectedIndex(g){const n=indices[g.id];return Number.isInteger(n)&&n>=0&&n<g.items.length?n:0}
function tracklistService(){
  if(tuned?.group.id==='NOVA')return 'Nova';
  if(tuned?.group.id==='Paradise')return 'Paradise';
  return '';
}
function render(){
  if(cursor!==null || historyPreview)return;
  clearTimeout(overlayTimer);
  const lastPlayed=current.live?.lastPlayed;
  const playedAt=lastPlayed?new Date(lastPlayed*1000).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'}):'';
  $('station').textContent=current.source+(tuned && favorites.includes(tuned.name)?' ★':'')+
    (lastPlayed?' · Last played '+playedAt:'');
  $('artist').textContent=current.live?.artist||current.live?.program||'';
  $('track').textContent=current.live?.title||current.connectionState||'Ready to play';
  for(const b of $('presets').querySelectorAll('[data-id]')){
    const selected=b.dataset.station?tuned?.name===b.dataset.station && active===tuned.group.id:b.dataset.id===active;
    b.classList.toggle('active',selected);
    b.setAttribute('aria-pressed',String(selected));
  }
}
let trackTimer,trackRequest=0,trackPending=false;
async function updateTrack(){
  clearTimeout(trackTimer);
  if(!tuned || $('audio').paused || trackPending)return;
  trackPending=true;
  const epoch=selectionEpoch,request=++trackRequest;
  let details;
  try{
    details=await api('/api/now-playing?station='+encodeURIComponent(tuned.name));
  }catch{details={}}
  if(epoch!==selectionEpoch || request!==trackRequest)return;
  trackPending=false;
  if($('audio').paused)return;
  if(JSON.stringify(details)!==JSON.stringify(current.live)){
    current.live=details;
    render();
  }
  const service=tracklistService();
  const retry=service && (!details.title || details.lastPlayed);
  const message=service+' track details unavailable. Retrying…';
  if(retry)$('status').textContent=message;
  else if(service && $('status').textContent===message){
    $('status').textContent=tuned.name+' audio connected.';
  }
  trackTimer=setTimeout(updateTrack,retry?5000:15000);
}
function stopPlayback(){
  clearTimeout(trackTimer);
  trackTimer=null;
  trackPending=false;
  selectionEpoch++;
  const audio=$('audio');audio.title='';audio.pause();audio.removeAttribute('src');audio.load();
}
function tune(station,mode=station.group.id,activate=true){
  closeBrowser();
  if(mode!=='SHUFFLE')shuffleOrigin=null;
  tuned=station;
  active=mode;
  indices[station.group.id]=station.index;
  if(activate){
    writePref('indices',indices);
    writePref('active',active);
    writePref('station',station.name);
    if(favorites.includes(station.name)){
      lastFavorite=station.name;
      writePref('lastFavorite',lastFavorite);
    }
  }
  stopPlayback();
  current={source:station.name};
  render();
  $('status').textContent='Press a preset or browse with the right knob.';
  if(activate){
    saveRadio({station:station.name});
    activateStation(station);
  }
}
function selectPreset(group,first=false){
  const index=first?0:(selectedIndex(group)+(active===group.id?1:0))%group.items.length;
  tune(byName.get(group.items[index][0]));
}
function cycleFavorites(){
  if(!favorites.length){
    overlay('No favorites','Hold FAVS to add this station');
    return;
  }
  const index=favorites.indexOf(lastFavorite);
  const next=active==='FAVS'?(index+1)%favorites.length:Math.max(index,0);
  tune(byName.get(favorites[next]),'FAVS');
}
function toggleFavorite(){
  closeBrowser();
  if(!tuned){
    overlay('FAVS','Choose a radio station first');
    return;
  }
  const index=favorites.indexOf(tuned.name);
  if(index<0){
    favorites.push(tuned.name);
    lastFavorite=tuned.name;
  }else{
    favorites.splice(index,1);
    if(lastFavorite===tuned.name)lastFavorite=favorites[0]||'';
    if(active==='FAVS'){
      active=tuned.group.id;
      writePref('active',active);
    }
  }
  saveRadio({favorite:tuned.name,enabled:index<0});
  writePref('favorites',favorites);
  writePref('lastFavorite',lastFavorite);
  render();
  overlay(tuned.name,index<0?'★ Added':'☆ Removed');
}
function shuffle(){
  if(active!=='SHUFFLE')shuffleOrigin=tuned;
  if(!remaining.length)remaining=extraStations.map(station=>station.name);
  const choices=remaining.filter(name=>name!==lastShuffle && name!==tuned?.name);
  const pool=choices.length?choices:remaining;
  lastShuffle=pool[Math.floor(Math.random()*pool.length)];
  remaining.splice(remaining.indexOf(lastShuffle),1);
  tune(byName.get(lastShuffle),'SHUFFLE');
}
function undoShuffle(){
  if(shuffleOrigin)tune(shuffleOrigin);
  else overlay('SHUFFLE','No previous station');
}
async function activateStation(station){
  const source=station.name;
  const audio=$('audio'), epoch=selectionEpoch;
  const adapter=window.connectOpenRadioStation;
  try{
    const connection=adapter(station,audio,metadata=>{
      if(epoch!==selectionEpoch)return;
      audio.title=metadata;
    });
    if(connection===false){
      current.connectionState='No stream URL';render();
      $('status').textContent=source+': no stream URL configured.';
      return;
    }
    current.adapter=true;
    current.connectionState='Connecting…';
    render();
    $('status').textContent='Connecting to '+source+'…';
    await connection;
    if(epoch!==selectionEpoch)return;
    current.connectionState=audio.paused?'Ready to play':'Playing';
    render();
    $('status').textContent=audio.paused?'Press a station preset to play.':source+' audio connected.';
    if(!audio.paused && !current.live && !trackTimer && !trackPending)updateTrack();
  }catch(e){
    if(epoch!==selectionEpoch)return;
    current.adapter=true;clearTimeout(trackTimer);trackTimer=null;trackPending=false;trackRequest++;current.live=null;current.connectionState='Playback unavailable';render();
    $('status').textContent=source+' connection failed: '+(e.message||'Audio unavailable');
  }
}
function overlay(label,value){
  closeBrowser();
  clearTimeout(overlayTimer);$('station').textContent=label;$('artist').textContent='';
  $('track').textContent=value;overlayTimer=setTimeout(render,1800);
}
// A hold fires once. Suppress the click generated on release, including after a turn.
function bindPress(button,press,hold,turn){
  let pointer=null, timer, consumed=false, axis=null, startX, startY, stepsTaken=0;
  const pixelsPerStep=10;
  function cancel(){
    clearTimeout(timer);
    pointer=null;
  }
  function startHold(){
    consumed=false;
    if(!hold || (button===volumeKnob && !compact))return;
    timer=setTimeout(()=>{
      consumed=true;
      hold();
    },600);
  }
  button.onpointerdown=event=>{
    if(event.button!==0 || !event.isPrimary)return;
    pointer=event.pointerId;
    button.setPointerCapture(pointer);
    axis=null;
    stepsTaken=0;
    startX=event.clientX;
    startY=event.clientY;
    startHold();
  };
  button.onpointermove=event=>{
    if(!turn || pointer!==event.pointerId)return;
    const horizontal=event.clientX-startX;
    const vertical=startY-event.clientY;
    if(!axis){
      if(consumed || Math.max(Math.abs(horizontal),Math.abs(vertical))<4)return;
      axis=Math.abs(horizontal)>=Math.abs(vertical)?'horizontal':'vertical';
      clearTimeout(timer);
      consumed=true;
    }
    const distance=axis==='horizontal'?horizontal:vertical;
    const steps=Math.trunc(distance/pixelsPerStep);
    if(steps!==stepsTaken)turn(steps-stepsTaken);
    stepsTaken=steps;
  };
  button.onpointerup=button.onpointercancel=button.onlostpointercapture=cancel;
  button.onblur=cancel;
  button.oncontextmenu=event=>event.preventDefault();
  button.onkeydown=event=>{
    if(event.key!=='Enter' && event.key!==' ')return;
    event.preventDefault();
    if(!event.repeat)startHold();
  };
  button.onkeyup=event=>{
    if(event.key!=='Enter' && event.key!==' ')return;
    event.preventDefault();
    cancel();
    if(!consumed)press();
  };
  button.onclick=event=>{
    if(!event.detail || !consumed)press();
  };
}
function addPreset(id,press,hold,description){
  const button=document.createElement('button');
  button.textContent=id==='Paradise'?'RP':id;
  if(id==='Paradise')button.setAttribute('aria-label','Radio Paradise');
  button.dataset.id=id;
  button.title=description;
  bindPress(button,press,hold);
  return button;
}
const presetButtons=new Map();
for(const group of groups){
  if(group===rest || group.id==='MEUH')continue;
  presetButtons.set(group.id,addPreset(group.id,()=>selectPreset(group),()=>selectPreset(group,true),
    'Hold to tune '+group.items[0][0]));
}
presetButtons.set('FAVS',addPreset('FAVS',cycleFavorites,toggleFavorite,'Hold to add or remove this station'));
presetButtons.set('SHUFFLE',addPreset('SHUFFLE',shuffle,undoShuffle,'Hold to return to the previous station'));
for(const [id,name] of [['MEUH','Radio Meuh']]){
  const button=addPreset(id,()=>tune(byName.get(name)),null,'Tune '+name);
  button.dataset.station=name;
  presetButtons.set(id,button);
}
const save=document.createElement('button');
save.id='save';
save.textContent='♥ SAVE';
save.onclick=saveCurrent;
presetButtons.set('SAVE',save);

function setLayout(){
  const order=['FIP','LYL','MEUH','NOVA','NTS','Paradise','WFMU','FAVS'];
  if(!compact)order.push('SHUFFLE','SAVE');
  $('presets').classList.toggle('ten',!compact);
  $('presets').replaceChildren(...order.map(key=>presetButtons.get(key)));
  $('layoutInfo').textContent=(compact?'8 keys':'10 keys')+' · Press Open Radio to switch layouts.';
  $('titleButton').setAttribute('aria-label','Open Radio, switch to '+(compact?10:8)+' keys');
  $('gestures').textContent=(compact?'Hold Volume to save. ':'Press SAVE to save. ')+
    'Hold a station preset for its first channel. Hold FAVS to add or remove a station. '+
    (compact?'Double-tap Browse to shuffle. Hold Browse after shuffling to go back.':'Hold SHUFFLE to go back.');
  volumeKnob.classList.toggle('saveOnHold',compact);
  $('saveHeart').hidden=!compact;
  syncVolumeUI();
  render();
}
$('titleButton').onclick=()=>{
  compact=!compact;
  writePref('layout',compact?8:10);
  setLayout();
};
$('infoButton').onclick=()=>$('infoDialog').showModal();
$('closeInfo').onclick=()=>$('infoDialog').close();
setLayout();
const knob=$('selectKnob');
let browseAngle=0, firstTap=0;
function closeBrowser(){
  firstTap=0;
  cursor=null;
  browseList=null;
  historyPreview=null;
  knob.setAttribute('aria-pressed','false');
}
function browse(steps=0){
  firstTap=0;
  clearTimeout(overlayTimer);
  browseAngle+=steps*30;
  knob.style.setProperty('--turn',browseAngle+'deg');
  if(historyPreview){
    const preview=historyPreview;
    if(!preview.tracks.length)return;
    preview.index=Math.max(0,Math.min(preview.tracks.length-1,preview.index+steps));
    const track=preview.tracks[preview.index];
    $('station').textContent=trackTime(preview.service,track.time)+' · '+(preview.index+1)+' / '+preview.tracks.length;
    $('artist').textContent=track.artist;
    $('track').textContent=track.title;
    return;
  }
  if(cursor===null){
    const group=tuned.group;
    const grouped=steps===0 && group!==rest && group.items.length>1;
    browseList=grouped?stations.filter(station=>station.group===group):stations;
    cursor=browseList.indexOf(tuned);
  }
  cursor=(cursor+steps+browseList.length)%browseList.length;
  const station=browseList[cursor];
  knob.setAttribute('aria-pressed','true');
  const label=browseList===stations?'All stations':browseList===extraStations?'Extra stations':station.group.id;
  $('station').textContent=label+' · '+(cursor+1)+' / '+browseList.length;
  $('artist').textContent=favorites.includes(station.name)?'★':'';
  $('track').textContent=station.name;
}
function confirmStation(){
  if(historyPreview)cancelBrowse();
  else if(cursor===null){
    browse();
    if(compact)firstTap=performance.now();
  }else if(compact && firstTap && performance.now()-firstTap<350)shuffle();
  else tune(browseList[cursor]);
}
function cancelBrowse(){
  closeBrowser();
  render();
}
function trackTime(service,time){
  return service==='Nova'?time+' Paris':new Date(time).toLocaleTimeString([],{hour:'2-digit',minute:'2-digit'});
}
async function holdBrowse(){
  if(cursor!==null || historyPreview)return cancelBrowse();
  if(compact && shuffleOrigin)return undoShuffle();
  const service=tracklistService();
  if(!service || player.paused){
    browseList=extraStations;
    cursor=Math.max(0,extraStations.indexOf(tuned));
    return browse();
  }
  clearTimeout(overlayTimer);
  const preview={service,index:0,tracks:[]};
  historyPreview=preview;
  knob.setAttribute('aria-pressed','true');
  $('station').textContent=tuned.name;
  $('artist').textContent='';
  $('track').textContent='Loading recent tracks…';
  try{
    const data=await getTracklist(service,{source:tuned.name,created_at:new Date().toISOString()});
    if(historyPreview!==preview)return;
    preview.tracks=data.tracks;
    if(preview.tracks.length)browse();
    else overlay('Tracklist','No recent tracks');
  }catch{
    if(historyPreview===preview)overlay('Tracklist','Unavailable');
  }
}
bindPress(knob,confirmStation,holdBrowse,browse);
knob.addEventListener('keydown',event=>{
  if(event.key==='Escape')cancelBrowse();
  else if(['ArrowRight','ArrowDown'].includes(event.key))browse(1);
  else if(['ArrowLeft','ArrowUp'].includes(event.key))browse(-1);
  else return;
  event.preventDefault();
});
knob.addEventListener('wheel',event=>{
  if(!event.deltaY)return;
  event.preventDefault();
  browse(Math.sign(event.deltaY));
},{passive:false});
function showVolume(){
  const level=deviceVolume?'Device buttons':playerLevel+'%';
  overlay('Volume',player.muted?'Muted':level);
}
function turnVolume(steps){
  if(!adjustable){
    showVolume();
    return;
  }
  if(deviceVolume){
    deviceVolume=false;
    playerLevel=100;
    writePref('deviceVolume',false);
  }
  const value=Math.max(0,Math.min(100,playerLevel+steps*5));
  player.volume=value/100;
  syncVolumeUI();
  showVolume();
}
bindPress(volumeKnob,()=>{
  player.muted=!player.muted;
  syncVolumeUI();
  showVolume();
},()=>{if(compact)saveCurrent()},turnVolume);
volumeKnob.addEventListener('keydown',event=>{
  if(['ArrowRight','ArrowUp'].includes(event.key))turnVolume(1);
  else if(['ArrowLeft','ArrowDown'].includes(event.key))turnVolume(-1);
  else return;
  event.preventDefault();
});
volumeKnob.addEventListener('wheel',event=>{
  if(!event.deltaY)return;
  event.preventDefault();
  turnVolume(-Math.sign(event.deltaY));
},{passive:false});
$('audio').addEventListener('volumechange',syncVolumeUI);
$('audio').addEventListener('error',()=>{
  if(current.adapter){
    if(current.adapter){clearTimeout(trackTimer);trackTimer=null;trackPending=false;trackRequest++;current.live=null;current.connectionState='Playback unavailable';render()}
    $('status').textContent='This browser could not play the selected audio source.';
  }
});
$('audio').addEventListener('playing',()=>{if(current.adapter){current.connectionState='Playing';render();updateTrack()}});
$('audio').addEventListener('waiting',()=>{if(current.adapter){current.connectionState='Buffering…';render()}});
$('audio').addEventListener('pause',()=>{if(current.adapter){clearTimeout(trackTimer);trackTimer=null;trackPending=false;trackRequest++;current.live=null;current.connectionState='Paused';render()}});
async function api(url,options){
  const res=await fetch(url,options);let data;
  try{data=await res.json()}catch{throw Error('The local server returned an invalid response.')}
  if(!res.ok)throw Error(data.error||'Request failed');
  return data;
}
const jsonRequest=(method,body)=>({method,headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
async function saveCurrent(){
  if(saving)return;saving=true;save.disabled=true;
  try{
    const item={source:tuned.name,live:true};
    const epoch=selectionEpoch;
    const saved=await api('/api/discoveries',jsonRequest('POST',item));
    if(epoch===selectionEpoch){
      overlay(saved.title?'Track saved':'Bookmark saved',saved.pending?'Checking for track…':'✓');
      $('status').textContent=saved.pending?'Bookmark saved. Checking the station for track details.':
        saved.title?'Saved '+[saved.artist,saved.title].filter(Boolean).join(' · '):'Bookmark saved.';
    }
    try{await refresh()}catch{$('status').textContent='Saved, but the library could not refresh.'}
  }catch(e){$('status').textContent='Could not save. '+e.message;overlay('Save failed','Try again')}
  finally{saving=false;save.disabled=false}
}
function timeLabel(seconds){
  const total=Math.floor(seconds),h=Math.floor(total/3600),m=Math.floor(total/60)%60,s=total%60;
  return (h?h+':'+String(m).padStart(2,'0'):m)+':'+String(s).padStart(2,'0');
}
const stationPages=new Set(stations.map(station=>safeLink(station.url)).filter(Boolean));
function discoveryLink(entry){
  const href=safeLink(entry.source_url);
  if(!href || stationPages.has(href))return '';
  return href;
}
function addDiscoveryLink(parent,href,label){
  const link=document.createElement('a');
  link.href=href;
  link.target='_blank';
  link.rel='noopener noreferrer';
  link.textContent=label+' ↗';
  parent.append(link);
  return link;
}
const releaseObserver=new IntersectionObserver(observations=>{
  for(const observation of observations){
    if(!observation.isIntersecting)continue;
    const element=observation.target;
    releaseObserver.unobserve(element);
    const entry=entries.find(e=>e.id===element.dataset.discovery);
    if(entry)resolveReleaseLinks(element,entry);
  }
});
async function resolveReleaseLinks(element,entry){
  try{
    const links=await api('/api/release-links',jsonRequest('POST',{artist:entry.artist,title:entry.title}));
    for(const [key,name] of [['discogs','Discogs'],['bandcamp','Bandcamp']]){
      const link=element.querySelector('[data-service="'+key+'"]');
      const href=safeLink(links[key]);
      if(link && href){
        link.href=href;
        link.textContent='Open on '+name+' ↗';
      }
    }
  }catch{
    // Search links remain usable when the metadata service is unavailable.
  }
}
function renderEntries(){
  releaseObserver.disconnect();
  const list=$('entries');list.replaceChildren();
  const term=$('search').value.trim().toLocaleLowerCase(),filter=$('filter').value;
  const filtered=entries.filter(e=>(filter==='all'||(filter==='tracks'?!!e.title:!e.title))&&
      [e.title,e.artist,e.source,e.context,e.source_url].join(' ').toLocaleLowerCase().includes(term));
  $('libraryStatus').textContent=entries.length?filtered.length+' of '+entries.length+' discoveries':'';
  if(!filtered.length){list.textContent=entries.length?'No matching discoveries.':'No discoveries yet. Press SAVE while listening.';return}
  for(const e of filtered){
    const a=document.createElement('article'),info=document.createElement('div'),title=document.createElement('strong'),
      meta=document.createElement('p'),notes=document.createElement('p'),actions=document.createElement('div'),
      del=document.createElement('button'),edit=document.createElement('button');
    title.textContent=e.title||(e.pending?'Bookmark · checking station…':'Bookmark');
    meta.textContent=[e.artist,stationName(e.source),new Date(e.created_at).toLocaleString()].filter(Boolean).join(' · ');
    notes.textContent=[e.context,e.position==null?'':(e.nts || e.source_url.includes('nts.live/shows/')?'Episode time ':'Position ')+timeLabel(e.position)].filter(Boolean).join(' · ');
    info.append(title,meta);if(notes.textContent)info.append(notes);
    const href=discoveryLink(e);
    if(href)addDiscoveryLink(info,href,href.includes('nts.live/shows/')?'Open episode':'Open saved link');
    if(e.artist && e.title){
      const query=new URLSearchParams({q:e.artist+' '+e.title});
      const discogs=addDiscoveryLink(info,'https://www.discogs.com/search/?'+query+'&type=all','Search Discogs');
      const bandcamp=addDiscoveryLink(info,'https://bandcamp.com/search?'+query,'Search Bandcamp');
      discogs.dataset.service='discogs';
      bandcamp.dataset.service='bandcamp';
      info.dataset.discovery=e.id;
      releaseObserver.observe(info);
    }
    actions.className='entryActions';
    edit.textContent='Edit';edit.onclick=()=>editEntry(e);
    del.textContent='Remove';del.onclick=async()=>{
      if(!confirm('Remove this discovery?'))return;
      del.disabled=true;
      try{await api('/api/discoveries/'+encodeURIComponent(e.id),{method:'DELETE'});await refresh()}
      catch(err){$('libraryStatus').textContent=err.message;del.disabled=false}
    };
    if(e.nova || e.paradise){
      const find=document.createElement('button');
      const service=e.nova?'Nova':'Paradise';
      find.textContent=service+' tracklist';
      find.onclick=()=>openStationTracklist(service,e);
      actions.append(find);
    }
    if(e.nts){
      const find=document.createElement('button');
      find.textContent='NTS tracklist';
      find.onclick=()=>openTracklist(e);
      actions.append(find);
    }
    actions.append(edit,del);a.append(info,actions);list.append(a);
  }
}
let pendingTimer;
async function refresh(){
  const token=++refreshToken;
  const result=await api('/api/discoveries');
  if(token!==refreshToken)return;
  clearTimeout(pendingTimer);
  if(result.some(entry=>entry.pending)){
    const delay=result.some(entry=>entry.pending && !entry.nts)?5000:300000;
    pendingTimer=setTimeout(()=>refresh().catch(()=>{$('libraryStatus').textContent='Could not refresh discoveries.'}),delay);
  }
  entries=result;$('count').textContent=entries.length?'('+entries.length+')':'';
  $('export').disabled=!entries.length;renderEntries();
}
function getTracklist(service,entry){
  return api('/api/'+service.toLowerCase()+'/tracklist',jsonRequest('POST',{
    source:entry.source,created_at:entry.created_at
  }));
}
async function openStationTracklist(service,entry){
  const canEdit=entry.id && !entry.title;
  const dialog=$('historyDialog');
  const list=$('historyTracks');
  const status=$('historyStatus');
  list.replaceChildren();
  $('historyLink').hidden=true;
  $('historyHeading').textContent=service+' tracklist';
  status.textContent='Checking '+service+'…';
  dialog.showModal();
  try{
    const data=await getTracklist(service,entry);
    if(!dialog.open)return;
    if(data.url){
      $('historyLink').href=data.url;
      $('historyLink').hidden=false;
    }
    const time=trackTime(service,data.time);
    status.textContent=entry.source+' · '+time+'. '+(data.tracks.length?
      (canEdit?'Choose a track to update the bookmark.':'Recent plays.'):
      'No tracks available for this time.');
    for(const track of data.tracks){
      const row=document.createElement(canEdit?'button':'div');
      const playedAt=trackTime(service,track.time);
      row.textContent=playedAt+' · '+track.artist+' — '+track.title;
      if(canEdit)row.onclick=async()=>{
        row.disabled=true;
        try{
          await api('/api/discoveries/'+encodeURIComponent(entry.id),jsonRequest('PATCH',{
            artist:track.artist,title:track.title
          }));
          dialog.close();
          await refresh();
        }catch(e){status.textContent=e.message;row.disabled=false}
      };
      list.append(row);
    }
  }catch(e){status.textContent=e.message}
}
$('closeHistory').onclick=()=>$('historyDialog').close();
let ntsEntry;
function openTracklist(entry){
  ntsEntry=entry;
  $('ntsBookmark').textContent=entry.source+' · '+new Date(entry.created_at).toLocaleString();
  $('ntsLink').value=entry.source_url.includes('/episodes/')?entry.source_url:'';
  $('ntsPosition').value=entry.position===null?'':timeLabel(entry.position);
  $('ntsStatus').textContent='Paste the NTS episode link. If you know the time within the episode, enter it to highlight a match.';
  $('ntsTracks').replaceChildren();
  $('ntsDialog').showModal();
  $('ntsForm').requestSubmit();
}
function episodePosition(value){
  if(!value.trim())return null;
  if(!/^(?:\d+:)?\d+:[0-5]\d$/.test(value.trim()))throw Error('Use mm:ss or h:mm:ss.');
  const parts=value.split(':').map(Number);
  if(parts.length===3 && parts[1]>=60)throw Error('Minutes must be below 60 in h:mm:ss.');
  return parts.reduce((total,part)=>total*60+part,0);
}
$('closeNts').onclick=()=>$('ntsDialog').close();
$('ntsForm').oninput=()=>$('ntsTracks').replaceChildren();
$('ntsForm').onsubmit=async event=>{
  event.preventDefault();
  const entry=ntsEntry;
  const list=$('ntsTracks');
  list.replaceChildren();
  $('loadNts').disabled=true;
  $('ntsLink').disabled=$('ntsPosition').disabled=true;
  $('ntsStatus').textContent='Checking NTS…';
  try{
    const position=episodePosition($('ntsPosition').value);
    const data=await api('/api/nts/tracklist',jsonRequest('POST',{
      source_url:$('ntsLink').value,position,source:entry.source,created_at:entry.created_at
    }));
    if(entry!==ntsEntry || !$('ntsDialog').open)return;
    $('ntsLink').value=data.source_url;
    if(data.position!==null)$('ntsPosition').value=timeLabel(data.position);
    $('ntsStatus').textContent=!data.tracks.length?'No published tracks yet. Try again later.':
      data.match.title?'One track covers that time. Choose it to update the bookmark.':
      'Choose a track to update the bookmark. No timed match was found.';
    for(const track of data.tracks){
      const choice=document.createElement('button');
      const match=track.artist===data.match.artist && track.title===data.match.title;
      choice.textContent=(match?'Match · ':'')+(track.offset===null?'':timeLabel(track.offset)+' · ')+track.artist+' — '+track.title;
      choice.classList.toggle('match',match);
      choice.onclick=async()=>{
        choice.disabled=true;
        try{
          await api('/api/discoveries/'+encodeURIComponent(entry.id),jsonRequest('PATCH',{
            artist:track.artist,title:track.title,source_url:data.source_url,
            position:match?data.position:track.offset
          }));
          $('ntsDialog').close();
          await refresh();
        }catch(e){$('ntsStatus').textContent=e.message;choice.disabled=false}
      };
      if(match)list.prepend(choice);
      else list.append(choice);
    }
  }catch(e){$('ntsStatus').textContent=e.message}
  finally{$('loadNts').disabled=$('ntsLink').disabled=$('ntsPosition').disabled=false}
};
function editEntry(e){
  editing=e.id;const form=$('editForm');
  for(const key of ['source','artist','title','source_url','context'])form.elements[key].value=e[key]||'';
  form.elements.source_url.value=discoveryLink(e);
  $('editError').textContent='';$('editDialog').showModal();
}
$('cancelEdit').onclick=()=>$('editDialog').close();
$('editForm').onsubmit=async event=>{
  event.preventDefault();$('saveEdit').disabled=true;
  try{const data=Object.fromEntries(new FormData($('editForm')));await api('/api/discoveries/'+encodeURIComponent(editing),jsonRequest('PATCH',data));$('editDialog').close();await refresh()}
  catch(e){if($('editDialog').open)$('editError').textContent=e.message;else $('libraryStatus').textContent=e.message}
  finally{$('saveEdit').disabled=false}
};
function tab(name){
  $('radio').hidden=name!=='radio';$('library').hidden=name!=='library';
  $('radioTab').setAttribute('aria-pressed',String(name==='radio'));$('libraryTab').setAttribute('aria-pressed',String(name==='library'));
  if(name==='library')refresh().catch(e=>{$('libraryStatus').textContent='Could not load discoveries. '+e.message});
}
$('radioTab').onclick=()=>tab('radio');$('libraryTab').onclick=()=>tab('library');
$('search').oninput=renderEntries;$('filter').onchange=renderEntries;
$('export').onclick=async()=>{
  try{await refresh();const url=URL.createObjectURL(new Blob([JSON.stringify(entries.map(({pending,nts,nova,paradise,...entry})=>entry),null,2)],{type:'application/json'}));const a=document.createElement('a');a.href=url;a.download='discoveries.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
  catch(e){$('libraryStatus').textContent='Could not export. '+e.message}
};
$('import').onclick=()=>$('importFile').click();
$('importFile').onchange=async()=>{
  const file=$('importFile').files[0];$('importFile').value='';if(!file)return;
  $('import').disabled=true;
  try{
    if(file.size>16*1024*1024)throw Error('File exceeds 16 MB.');
    const data=JSON.parse(await file.text());
    if(!Array.isArray(data))throw Error('Select an Open Radio discoveries JSON export.');
    if(!confirm('Merge '+data.length+' discoveries into your library? Existing IDs will be kept.'))return;
    const result=await api('/api/discoveries/import',jsonRequest('POST',data));await refresh();
    $('libraryStatus').textContent='Imported '+result.added+'; skipped '+result.skipped+' existing IDs.';
  }catch(e){$('libraryStatus').textContent='Could not import. '+e.message}
  finally{$('import').disabled=false}
};
$('export').disabled=true;
const savedMode=readPref('active','MEUH');
if(savedMode==='RP' && indices.Paradise===undefined)indices.Paradise=indices.RP;
const savedGroupId={RP:'Paradise',MIXES:'NTS'}[savedMode] || savedMode;
const savedGroup=groups.find(g=>g.id===savedGroupId) || byName.get('Radio Meuh').group;
if(savedMode==='MIXES' && Number.isInteger(indices.MIXES) && indices.MIXES>=0){
  indices.NTS=indices.MIXES+2;
}
const fallbackName=savedMode==='REST' && indices.REST===13?'WFMU (New Jersey)':
  savedMode==='REST' && indices.REST===14?'Kiosk Radio':savedGroup.items[selectedIndex(savedGroup)][0];
const savedName=savedMode==='WORLD'?rest.items[indices.WORLD]?.[0]:
  savedMode==='KIOSK'?'Kiosk Radio':readPref('station',fallbackName);
const initial=byName.get(stationName(savedName))||byName.get('Radio Meuh');
// Capture legacy values before the first render writes the local fallback.
const legacy=readPref('favorites',null)!==null || readPref('active',null)!==null;
let seed=legacy?{station:initial.name,favorites:[...new Set(['Radio Meuh',...favorites])],
  lastFavorite:favorites.includes(lastFavorite)?lastFavorite:''}:null;
tune(initial,savedMode==='FAVS' && favorites.includes(initial.name)?'FAVS':initial.group.id,false);

let radioQueue=Promise.resolve(), radioVersion=0, pendingWrites=0;
let lastSharedStation=null;
function applyRadio(state){
  const previous=favorites, previousLast=lastFavorite;
  favorites=state.favorites.map(stationName).filter(name=>byName.has(name));
  lastFavorite=favorites.includes(stationName(state.lastFavorite))?stationName(state.lastFavorite):favorites[0]||'';
  const changed=previous.length!==favorites.length || previous.some((name,i)=>name!==favorites[i]);
  const station=byName.get(stationName(state.station));
  if(state.initialized){
    if(changed)writePref('favorites',favorites);
    if(previousLast!==lastFavorite)writePref('lastFavorite',lastFavorite);
    if(station && lastSharedStation!==station){
      lastSharedStation=station;
      writePref('station',station.name);
      writePref('active',active==='FAVS' && tuned===station?'FAVS':station.group.id);
    }
  }
  // A remote selection must never interrupt playback or discard edits.
  if(station && station!==tuned && !current.adapter && cursor===null && !historyPreview){
    tune(station,station.group.id,false);
  }else if(changed){
    if(cursor!==null)browse();
    else render();
  }
}
async function loadRadio(){
  const version=++radioVersion;
  try{
    let state=await api('/api/radio');
    if(!state.initialized && seed)state=await api('/api/radio',jsonRequest('PATCH',seed));
    seed=null;
    if(version===radioVersion && !pendingWrites)applyRadio(state);
  }catch{
    if(version===radioVersion)$('status').textContent='Shared preferences unavailable. Using this browser’s settings.';
  }
}
function saveRadio(change){
  const version=++radioVersion;
  pendingWrites++;
  radioQueue=radioQueue.then(async()=>{
    try{
      if(seed){
        await api('/api/radio',jsonRequest('PATCH',seed));
        seed=null;
      }
      const state=await api('/api/radio',jsonRequest('PATCH',change));
      if(version===radioVersion)applyRadio(state);
    }catch{
      $('status').textContent='Could not save shared preferences. Check the server connection.';
    }finally{
      pendingWrites--;
    }
  });
}
function syncRadio(){
  if(!document.hidden && !pendingWrites)radioQueue=loadRadio();
}
syncRadio();
document.addEventListener('visibilitychange',syncRadio);
setInterval(syncRadio,15000);

refresh().catch(()=>{$('status').textContent='Could not connect to discovery database.'});
