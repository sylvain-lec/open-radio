'use strict';
const groups = [
  {id:'NTS',items:[['NTS 1','https://www.nts.live/','https://stream-relay-geo.ntslive.net/stream?client=direct'],['NTS 2','https://www.nts.live/','https://stream-relay-geo.ntslive.net/stream2?client=direct']]},
  {id:'MIXES',items:[['Slow Focus','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape?client=direct'],['Island Time','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape21?client=direct'],['The Tube','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape26?client=direct'],
    ['Poolside','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape4?client=direct'],
    ['Low Key','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape2?client=direct'],
    ['Memory Lane','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape6?client=direct'],
    ['4 to the Floor','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape5?client=direct'],
    ['Sheet Music','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape35?client=direct'],
    ['Feelings','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape27?client=direct'],
    ['Expansions','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape3?client=direct'],
    ['Labyrinth','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape31?client=direct'],
    ['Sweat','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape24?client=direct'],
    ['Otaku','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape36?client=direct'],
    ['The Pit','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape34?client=direct'],
    ['Field Recordings','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape23?client=direct'],
    ['Rap House','https://www.nts.live/infinite-mixtapes','https://stream-mixtape-geo.ntslive.net/mixtape22?client=direct']]},
  {id:'MEUH',items:[['Radio Meuh','https://www.radiomeuh.com/','https://radiomeuh2.ice.infomaniak.ch/radiomeuh2-128.mp3']]},
  {id:'NOVA',items:[
    ['Radio Nova','https://www.nova.fr/','https://novazz.ice.infomaniak.ch/novazz-128.mp3'],
    ['Santa Nova','https://www.nova.fr/radios','https://novasanta.ice.infomaniak.ch/novasanta-128.mp3'],
    ['Nova Classics','https://www.nova.fr/radios','https://nova-vnt.ice.infomaniak.ch/nova-vnt-128.mp3'],
    ['Nova Sono Mondiale','https://www.nova.fr/radios','https://novaworld.ice.infomaniak.ch/novaworld-128.mp3'],
    ['Nouvo Nova','https://www.nova.fr/radios','https://nova-nouvo.ice.infomaniak.ch/nova-nouvo-128.mp3'],
    ['Nova Danse','https://www.nova.fr/radios','https://nova-dance.ice.infomaniak.ch/nova-dance-128.mp3'],
    ['Nova Reggae','https://www.nova.fr/radios','https://nova-reggae.ice.infomaniak.ch/nova-reggae-128.mp3'],
    ['Nova Soul','https://www.nova.fr/radios','https://nova-soul.ice.infomaniak.ch/nova-soul-128.mp3'],
    ['Nova Hip-Hop','https://www.nova.fr/radios','https://nova-odn.ice.infomaniak.ch/nova-odn-128.mp3'],
    ['Nova la nuit','https://www.nova.fr/radios','https://nova-ln.ice.infomaniak.ch/nova-ln-128.mp3']]},
  {id:'FIP',items:[['FIP','https://www.radiofrance.fr/fip','https://icecast.radiofrance.fr/fip-hifi.aac?id=radiofrance'],['FIP Jazz','https://www.radiofrance.fr/fip','https://icecast.radiofrance.fr/fipjazz-hifi.aac?id=radiofrance'],
    ['FIP Groove','https://www.radiofrance.fr/fip','https://icecast.radiofrance.fr/fipgroove-hifi.aac?id=radiofrance'],
    ['FIP World','https://www.radiofrance.fr/fip','https://icecast.radiofrance.fr/fipworld-hifi.aac?id=radiofrance'],
    ['FIP Electro','https://www.radiofrance.fr/fip','https://icecast.radiofrance.fr/fipelectro-hifi.aac?id=radiofrance']]},
  {id:'Paradise',items:[
    ['Paradise Main Mix','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/flac'],
    ['Paradise Mellow Mix','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/mellow-flac'],
    ['Paradise Rock Mix','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/rock-flac'],
    ['Paradise The Globe','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/global-flac'],
    ['Paradise Beyond','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/beyond-flac'],
    ['Paradise Velvet','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/velvet-flac'],
    ['Paradise Parasoul','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/parasoul-flac'],
    ['Paradise Sanctuary','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/sanctuary'],
    ['Paradise Serenity','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/serenity-flac'],
    ['Paradise KFAT','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/kfat-flac'],
    ['Paradise Radio 2050','https://radioparadise.com/listen/stream-links','https://stream.radioparadise.com/radio2050-flac']]},
  {id:'REST',items:[['Worldwide FM','https://worldwidefm.net/','https://worldwide-fm.radiocult.fm/stream'],['Dublab','https://www.dublab.com/','https://dublab.out.airtime.pro/dublab_a'],
    ['DO!!YOU!!!RADIO (London)','','https://doyouworld.out.airtime.pro/doyouworld_a'],
    ['Refuge Worldwide (Berlin)','','https://streaming.radio.co/s3699c5e49/listen'],
    ['Le Mellotron (Paris)','','https://listen.radioking.com/radio/477719/stream/534044'],
    ['LYL Radio (Lyon)','','https://radio.lyl.live/hls/live.m3u8'],
    ['Noods (Bristol)','','https://noods-radio.radiocult.fm/stream'],
    ['Soho Radio (London)','','https://sohoradiomusic.doughunt.co.uk:8010/320mp3'],
    ['Dublin Digital Radio','','https://dublin-digital-radio.radiocult.fm/stream'],
    ['Cashmere (Berlin)','','https://cashmereradio.out.airtime.pro/cashmereradio_b'],
    ['Movement (Athens)','','https://movementathens.out.airtime.pro/movementathens_a'],
    ['Radio alHara (Bethlehem)','','https://stream.radioalhara.net/ra'],
    ['n10.as (Montreal)','','https://n10as.radiocult.fm/stream'],
    ['KEXP (Seattle)','','https://kexp.streamguys1.com/kexp160.aac'],
    ['WFMU (New Jersey)','','https://stream0.wfmu.org/freeform-128k'],['Kiosk Radio','https://kioskradio.com/','https://kioskradiobxl.out.airtime.pro/kioskradiobxl_b']]}
];
async function stationMetadata(source, signal) {
  const response = await fetch(source, {method: 'HEAD', signal, credentials: 'omit'});
  if (!response.ok) return '';
  const headers = response.headers;
  const type = (headers.get('content-type') || '').split(';')[0].trim().toLowerCase();
  const codec = {
    'application/vnd.apple.mpegurl': 'HLS', 'application/x-mpegurl': 'HLS',
    'application/ogg': 'Ogg',
    'audio/mpeg': 'MP3', 'audio/mp3': 'MP3', 'audio/aac': 'AAC',
    'audio/aacp': 'AAC+', 'audio/ogg': 'Ogg', 'audio/flac': 'FLAC'
  }[type];
  const info = headers.get('ice-audio-info') || '';
  const rate = headers.get('icy-br') || info.match(/(?:^|;)\s*bitrate=(\d+)(?=;|$)/i)?.[1];
  const bitrate = /^\d+$/.test(rate) && Number(rate) > 0 ? Number(rate) + ' kbps' : '';
  return [codec, bitrate].filter(Boolean).join(' · ');
}

window.connectOpenRadioStation = function (station, audio, onMetadata) {
  let source = station.stream;
  if (!source) return false;
  if (source.endsWith('.m3u8') && !audio.canPlayType('application/vnd.apple.mpegurl')) {
    throw new Error('This browser needs native HLS support. Try Safari.');
  }
  // Radio Paradise delivers FLAC inside Ogg. Use AAC where that format is unsupported.
  const paradise = 'https://stream.radioparadise.com/';
  if (source.startsWith(paradise) && source.endsWith('flac') &&
      !audio.canPlayType('audio/ogg; codecs="flac"')) {
    const path = source.slice(paradise.length);
    const fallback = path === 'flac' ? 'aac-320' :
      path === 'serenity-flac' ? 'serenity' : path.replace(/-flac$/, '-320');
    source = paradise + fallback;
  }
  audio.src = source;
  const playback = audio.play();
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 5000);
  stationMetadata(source, controller.signal)
    .catch(() => '')
    .then(onMetadata)
    .finally(() => clearTimeout(timeout));
  return playback;
};
