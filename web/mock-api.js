/* Demo: ersetzt das Board. Die Seite ist unverändert die aus web/playlist.html, darüber nur Display und Tasten.
   Die Songs kommen aus dem Code der Firmware (web/playlist-view.js), alle sind erfunden. */
(function () {
  var fresh = new URLSearchParams(location.search).has('vorschau'), real = window.fetch, favorites = '';
  /* Alle Seiten auf h0lzh0lz.github.io teilen sich einen Speicher, darum mit Vorsatz. In der Vorschau wird nichts gelesen oder gespeichert. */
  window.demoStorage = {
    getItem: function (k) { return fresh ? null : localStorage.getItem('seratocompanion.playlist.' + k); },
    setItem: function (k, v) { if (!fresh) { localStorage.setItem('seratocompanion.playlist.' + k, v); } }
  };
  var view = window.view = new PlaylistView(document.getElementById('lcd'));
  window.fetch = function (url, o) {
    if (url === 'api/liste') { return view.ready.then(function () { return new Response(view.list()); }); }
    if (url === 'api/favoriten') {
      if (o && o.method === 'POST') { favorites = o.body; }
      var some = favorites && favorites !== '[]';
      return Promise.resolve(new Response(some ? favorites : null, { status: some ? 200 : 204 }));
    }
    return real.apply(this, arguments);
  };
  /* Tasten wie am Board: lang ab 0,7 s oder Doppelklick, kurz erst nach 0,3 s ohne zweiten Druck */
  [['kBoot', 'boot'], ['kKey', 'key']].forEach(function (k) {
    var b = document.getElementById(k[0]), hold = 0, wait = 0, done = false;
    b.addEventListener('pointerdown', function () { done = false; hold = setTimeout(function () { done = true; view.press(k[1], true); }, 700); });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (e) { b.addEventListener(e, function () { clearTimeout(hold); }); });
    b.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    b.addEventListener('click', function () {
      if (done) { done = false; return; }
      if (wait) { clearTimeout(wait); wait = 0; view.press(k[1], true); return; }
      wait = setTimeout(function () { wait = 0; view.press(k[1], false); }, 300);
    });
  });
  var TEXT = { de: ['kurz: Ansicht · lang: im Wechsel', 'kurz: Sprache · lang: Hintergrund'], en: ['short: view · long: rotate views', 'short: language · long: background'],
    es: ['corto: vista · largo: alternar', 'corto: idioma · largo: fondo'] };
  function texts() {
    var l = document.documentElement.lang;
    document.querySelector('#kBoot span').textContent = TEXT[l][0]; document.querySelector('#kKey span').textContent = TEXT[l][1];
    view.ready.then(function () { view.set(-1, -1, { en: 0, de: 1, es: 2 }[l]); });      // Display in der Sprache der Seite
  }
  new MutationObserver(texts).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  texts();
})();
