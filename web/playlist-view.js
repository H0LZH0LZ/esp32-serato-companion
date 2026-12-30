/* Das Playlist-Display im Browser: Code der Firmware als WebAssembly (PLAYLIST_WASM), gefüttert mit erfundenen Songs
   über dasselbe USB-Protokoll wie vom PC-Programm (laptop/anzeige.py). Benutzt von Projektseite und Demo.
     const v = new PlaylistView(canvas, {mode: 1, tone: 0, base: 'demo/'}); await v.ready; v.press('boot', false); v.next();
   Im Bereich „Display“ der Playlist-Seite (web/board.js): new PlaylistView(canvas, {wasm: 'display.wasm'}); v.show(liste); v.caps(element);
   dann zeigt es die Songs der Seite. Die Tasten ändern nur dieses Bild, nie das echte Display.
   mode: 0 im Wechsel, 1 QR-Code, 2 Cover, 3 nur der Titel. tone: 0 schwarz, 1 grau, 2 weiß. */
(function () {
  var SONGS = [['Die Testpiloten', 'Nullpunkt'], ['Lina Beispiel', 'Sommer im Konjunktiv'], ['Muster & Söhne', 'Größer als Übermut'],
    ['The Placeholders', 'Lorem Ipsum (Extended Club Mix)'], ['DJ Dummy', 'Null Eins Null'], ['Orquesta Ficticia', 'Canción de Prueba'],
    ['Mockingbirds', 'Fake It Slow'], ['Lina Beispiel', 'Zweite Näherung'], ['The Placeholders', 'Your Text Here'], ['Variable X', 'Unbekannte Größe']];
  var BARE = 6;                                   // dieser Song hat kein Cover, dann tanzt auf dem Display der Equalizer
  var LENGTH = 230000, table = [];
  for (var n = 0; n < 256; n++) { var c = n; for (var k = 0; k < 8; k++) { c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1; } table[n] = c >>> 0; }
  function crc(b) { var c = 0xFFFFFFFF; for (var i = 0; i < b.length; i++) { c = table[(c ^ b[i]) & 255] ^ (c >>> 8); } return ((c ^ 0xFFFFFFFF) >>> 0).toString(16).padStart(8, '0'); }
  var bytes = function (s) { return new TextEncoder().encode(s); };
  /* Titel in Schriften, die das Board nicht hat, malt der Browser und schickt sie als Bild. Gleiche Regeln wie laptop/schrift.py */
  var foreign = function (s) { return /[\p{L}\p{M}]/u.test(s.normalize('NFC').replace(/[\u0000-\u017F\u0218-\u021B\u1E9E\uFE0F]/g, '')); };
  var pad = null;
  function strip(s, size, high, base) {
    var rtl = /^[^\p{L}]*[\p{Script=Hebrew}\p{Script=Arabic}\p{Script=Syriac}\p{Script=Thaana}\p{Script=Nko}]/u.test(s), m, up, down, w;
    s = s.normalize('NFC').replace(/[\p{So}\p{Sk}\p{Cn}\p{Co}\p{Cs}\p{Cc}\uFE0F]/gu, '').replace(/\s+/g, ' ').trim();
    pad = pad || document.createElement('canvas').getContext('2d', { willReadFrequently: true });
    function set() { pad.font = '700 ' + size + 'px Raleway,"Segoe UI",system-ui,sans-serif'; pad.direction = rtl ? 'rtl' : 'ltr'; pad.textAlign = 'left'; pad.fillStyle = '#fff'; }
    for (var i = 0; i < 6; i++) {                 // manche Schriften sind höher als Latein: dann etwas kleiner
      set(); m = pad.measureText(s); up = Math.ceil(m.actualBoundingBoxAscent); down = Math.ceil(m.actualBoundingBoxDescent);
      if (up + down <= high) { break; }
      size = Math.min(size - 1, Math.floor(size * high / (up + down)));
    }
    while ((w = Math.ceil(pad.measureText(s).width) + 4) > 1600) { s = Array.from(s).slice(0, -4).join('').trim() + '…'; }
    pad.canvas.width = w; pad.canvas.height = high; set();
    pad.fillText(s, 1, Math.max(up, Math.min(base, high - down)));
    var p = pad.getImageData(0, 0, w, high).data, row = (w + 1) >> 1, b = new Uint8Array(4 + row * high);
    b.set([high, rtl ? 1 : 0, w & 255, w >> 8]);
    for (var y = 0; y < high; y++) { for (var x = 0; x < w; x++) { b[4 + y * row + (x >> 1)] |= (p[(y * w + x) * 4 + 3] >> 4) << (x & 1 ? 0 : 4); } }
    return b;
  }
  var id = function (i) { return 'c0ffee' + String(i % SONGS.length).padStart(2, '0'); };      // erfundene Kennung, Datei in demo/cover/

  window.PlaylistView = function (cv, o) {
    var self = this, ctx = cv.getContext('2d'), ex = null, number = 5, since = Date.now() - 83000, cable = true, sent = {}, lastAlive = 0, place = null, placed = 0, painted = [];
    o = o || {};
    cv.width = 320; cv.height = 170;
    function text(p) { var u = new Uint8Array(ex.memory.buffer), e = p; while (u[e]) { e++; } return new TextDecoder().decode(u.slice(p, e)); }
    function usb(b) {
      var room = ex.size(), out = '';
      for (var i = 0; i < b.length; i += room) {
        var part = b.subarray(i, i + room);
        var to = ex.buffer();                     // erst aufrufen, dann memory.buffer holen: Wächst dabei der Speicher, ist der alte ungültig
        new Uint8Array(ex.memory.buffer).set(part, to);
        out += text(ex.usb(part.length, performance.now()));
      }
      return out;
    }
    function song(i) {
      var s = SONGS[i % SONGS.length], t = new Date(since - (number - i) * LENGTH);
      return { zeit: String(t.getHours()).padStart(2, '0') + ':' + String(t.getMinutes()).padStart(2, '0'), interpret: s[0], titel: s[1], cover: i % SONGS.length === BARE ? '' : id(i) };
    }
    function alive() {
      if (!cable) { return; }
      lastAlive = Date.now();
      if (o.wasm) {                               // Stelle im Song von der Seite, dazwischen selbst weiterzählen
        usb(bytes(place ? 'SC! ' + Math.round(Math.min(place.laenge, place.ort + (place.laeuft ? Date.now() - placed : 0))) + ' ' + Math.round(place.laenge) + ' ' + (place.laeuft ? 1 : 0) + '\n' : 'SC!\n'));
        return;
      }
      usb(bytes('SC! ' + Math.min(LENGTH, Date.now() - since) + ' ' + LENGTH + ' 1\n'));
    }
    function sendList() {
      if (!cable) { return; }
      var now = song(number), played = [];
      for (var i = number - 1; i >= Math.max(0, number - 12); i--) { played.push(song(i)); }
      var b = bytes([now.titel, now.interpret, JSON.stringify(now), JSON.stringify(played)].join('\n'));
      alive();
      usb(bytes('SC1 ' + b.length + ' ' + crc(b) + '\n')); usb(b);
    }
    function sendCover(i) {
      var name = id(i);
      if (sent[name] || i % SONGS.length === BARE) { return Promise.resolve(); }
      return fetch((o.base || '') + 'cover/' + name + '.jpg').then(function (r) { if (!r.ok) { throw 0; } return r.arrayBuffer(); }).then(function (a) {
        var b = new Uint8Array(a);
        sent[name] = 1;
        usb(bytes('COV ' + name + ' ' + b.length + ' ' + crc(b) + '\n')); usb(b);
      }).catch(function () {});                   // ohne Cover zeigt das Display seinen Platzhalter
    }
    self.next = function () { number++; since = Date.now(); return sendCover(number).then(sendList); };
    self.seek = function (left) { since = Date.now() - LENGTH + left; alive(); };          // springt vor das Ende
    self.cable = function (on) { if (on !== undefined) { cable = on; if (on) { sendList(); } } return cable; };
    self.press = function (key, long) { if (ex) { ex.press(key === 'key' ? 1 : 0, long ? 1 : 0, performance.now()); } };
    self.set = function (mode, tone, lang) { if (ex) { ex.set(mode, tone, lang); } };
    self.time = function (p) { place = p && p.laenge ? p : null; placed = Date.now(); alive(); };       // {ort, laenge, laeuft} in ms oder null
    self.show = function (data) {
      var now = data.laufend, name = now && now.cover;
      function send(head, b) { usb(bytes(head + b.length + ' ' + crc(b) + '\n')); usb(b); }
      function paint(s, sizes) {                  // Größe, Höhe, Grundlinie wie in playlist_display/fonts.h
        if (!s || !foreign(s) || painted.indexOf(s) >= 0) { return; }
        sizes.forEach(function (z) { send('TXT ' + crc(bytes(s)) + ' ', strip(s, z[0], z[1], z[2])); });
        painted = painted.concat(s).slice(-4);    // je zwei Bilder, das Board behält acht
      }
      function songs() {
        if (now) { paint(now.titel, [[30, 35, 28], [40, 47, 38]]); paint(now.interpret, [[18, 21, 17], [23, 27, 22]]); }
        alive(); send('SC1 ', bytes([now ? now.titel : '', now ? now.interpret : '', JSON.stringify(now), JSON.stringify(data.gespielt)].join('\n')));
      }
      songs();
      if (!name || sent[name]) { return; }
      sent[name] = 1;
      fetch('cover/' + name + '.jpg').then(function (r) { if (!r.ok) { throw 0; } return r.arrayBuffer(); })
        .then(function (a) { send('COV ' + name + ' ', new Uint8Array(a)); }).catch(function () { delete sent[name]; });
    };
    /* Tasten wie am Board: lang ab 0,7 s oder Doppelklick, kurz erst nach 0,3 s ohne zweiten Druck */
    self.caps = function (root) {
      root.querySelectorAll('[data-key]').forEach(function (b) {
        var key = b.dataset.key, hold = 0, wait = 0, done = false;
        b.addEventListener('pointerdown', function () { done = false; hold = setTimeout(function () { done = true; self.press(key, true); }, 700); });
        ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (e) { b.addEventListener(e, function () { clearTimeout(hold); }); });
        b.addEventListener('contextmenu', function (e) { e.preventDefault(); });
        b.addEventListener('click', function () {
          if (done) { done = false; return; }
          if (wait) { clearTimeout(wait); wait = 0; self.press(key, true); return; }
          wait = setTimeout(function () { wait = 0; self.press(key, false); }, 300);
        });
      });
    };
    self.list = function () { return ex ? text(ex.list(performance.now())) : '{"laufend":null,"gespielt":[]}'; };
    self.ready = Promise.resolve().then(function () {
      return o.wasm ? fetch(o.wasm).then(function (r) { if (!r.ok) { throw 0; } return r.arrayBuffer(); }) : Uint8Array.from(atob(window.PLAYLIST_WASM), function (c) { return c.charCodeAt(0); });
    }).then(function (code) {
      // Die C++-Bibliothek bringt Verweise auf Dateifunktionen mit, die nie aufgerufen werden
      var none = new Proxy({}, { get: function () { return function () { return 0; }; } });
      return WebAssembly.instantiate(code, { wasi_snapshot_preview1: none });
    }).then(function (r) {
      ex = r.instance.exports;
      if (ex._initialize) { ex._initialize(); }
      ex.set(o.mode === undefined ? -1 : o.mode, o.tone === undefined ? -1 : o.tone, o.lang === undefined ? -1 : o.lang);
      return o.wasm ? 0 : sendCover(number);
    }).then(function () {
      if (!o.wasm) { sendList(); }
      var visible = true, drawn = 0;
      if (window.IntersectionObserver) { new IntersectionObserver(function (e) { visible = e[e.length - 1].isIntersecting; }).observe(cv); }
      requestAnimationFrame(function loop(t) {
        requestAnimationFrame(loop);
        if (!o.wasm && Date.now() - since > LENGTH + 2000) { self.next(); }      // nach dem Ende kommt der nächste Song
        if (Date.now() - lastAlive > 2000) { alive(); }
        if (!visible || t - drawn < 30) { return; }
        drawn = t;
        var at = ex.frame(performance.now());     // auch hier zuerst
        ctx.putImageData(new ImageData(new Uint8ClampedArray(ex.memory.buffer, at, 320 * 170 * 4), 320, 170), 0, 0);
      });
      return self;
    });
  };
})();
