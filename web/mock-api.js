/* Demo: ersetzt das Board. Die Seite ist unverändert die aus web/playlist.html, alle Songs sind erfunden. */
(function () {
  var SONGS = [['Die Testpiloten', 'Nullpunkt'], ['Lina Beispiel', 'Sommer im Konjunktiv'], ['Muster & Söhne', 'Größer als Übermut'],
    ['The Placeholders', 'Lorem Ipsum (Extended Club Mix)'], ['DJ Dummy', 'Null Eins Null'], ['Orquesta Ficticia', 'Canción de Prueba'],
    ['Mockingbirds', 'Fake It Slow'], ['Lina Beispiel', 'Zweite Näherung'], ['The Placeholders', 'Your Text Here'], ['Variable X', 'Unbekannte Größe']];
  var BARE = 6, LENGTH = 230000, number = 5, since = Date.now() - 83000;      // Song 6 hat kein Cover, dann tanzt auf dem Display der Equalizer
  var fresh = new URLSearchParams(location.search).has('vorschau'), real = window.fetch, favorites = '';
  /* Alle Seiten auf h0lzh0lz.github.io teilen sich einen Speicher, darum mit Vorsatz. In der Vorschau wird nichts gelesen oder gespeichert. */
  window.demoStorage = {
    getItem: function (k) { return fresh ? null : localStorage.getItem('seratocompanion.playlist.' + k); },
    setItem: function (k, v) { if (!fresh) { localStorage.setItem('seratocompanion.playlist.' + k, v); } }
  };
  function song(i) {
    var n = i % SONGS.length, t = new Date(since - (number - i) * LENGTH), two = function (x) { return String(x).padStart(2, '0'); };
    return { zeit: two(t.getHours()) + ':' + two(t.getMinutes()), interpret: SONGS[n][0], titel: SONGS[n][1], cover: n === BARE ? '' : 'c0ffee' + two(n) };
  }
  window.demo = { next: function () { number++; since = Date.now(); }, ende: function (s) { since = Date.now() - LENGTH + s * 1000; } };      // ende: springt vor das Ende
  function list() {
    if (Date.now() - since > LENGTH) { window.demo.next(); }
    var played = [];
    for (var i = number - 1; i >= Math.max(0, number - 12); i--) { played.push(song(i)); }
    return JSON.stringify({ laufend: song(number), gespielt: played });
  }
  window.fetch = function (url, o) {
    if (url === 'api/liste') { return Promise.resolve(new Response(list())); }
    if (url === 'api/version') { return Promise.resolve(new Response('{"art":"Firmware","v":"Demo"}')); }
    if (url === 'api/stelle') { return Promise.resolve(new Response(JSON.stringify({ ort: Math.min(LENGTH, Date.now() - since), laenge: LENGTH, laeuft: true }))); }
    if (url === 'api/favoriten') {
      if (o && o.method === 'POST') { favorites = o.body; }
      var some = favorites && favorites !== '[]';
      return Promise.resolve(new Response(some ? favorites : null, { status: some ? 200 : 204 }));
    }
    return real.apply(this, arguments);
  };
})();
