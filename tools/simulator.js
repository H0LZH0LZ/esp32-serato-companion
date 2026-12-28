/* Simulation: Display und Tasten über der echten Playlist-Seite, wie in der Demo (web/mock-api.js). Bild und Tastendrücke gehen an tools/simulator.py. */
(function () {
  var ctx = document.getElementById('lcd').getContext('2d'), rgba = ctx.createImageData(320, 170);
  function draw() {
    return fetch('/bild').then(function (r) { return r.arrayBuffer(); }).then(function (a) {
      var p = new Uint16Array(a);
      for (var i = 0; i < p.length; i++) { var v = p[i]; rgba.data.set([(v >> 11) * 255 / 31, (v >> 5 & 63) * 255 / 63, (v & 31) * 255 / 31, 255], i * 4); }
      ctx.putImageData(rgba, 0, 0);
    });
  }
  (function loop() { (document.hidden ? Promise.resolve() : draw()).catch(function () {}).then(function () { setTimeout(loop, document.hidden ? 500 : 33); }); })();
  function press(key) { fetch('/' + key, { method: 'POST' }); }
  /* Tasten wie am Board: lang ab 0,7 s oder Doppelklick, kurz erst nach 0,3 s ohne zweiten Druck */
  [['kBoot', 'boot'], ['kKey', 'key']].forEach(function (k) {
    var b = document.getElementById(k[0]), hold = 0, wait = 0, done = false;
    b.addEventListener('pointerdown', function () { done = false; hold = setTimeout(function () { done = true; press(k[1] + '-lang'); }, 700); });
    ['pointerup', 'pointerleave', 'pointercancel'].forEach(function (e) { b.addEventListener(e, function () { clearTimeout(hold); }); });
    b.addEventListener('contextmenu', function (e) { e.preventDefault(); });
    b.addEventListener('click', function () {
      if (done) { done = false; return; }
      if (wait) { clearTimeout(wait); wait = 0; press(k[1] + '-lang'); return; }
      wait = setTimeout(function () { wait = 0; press(k[1]); }, 300);
    });
  });
  var TEXT = { de: ['kurz: Ansicht · lang: im Wechsel', 'kurz: Sprache · lang: Hintergrund'], en: ['short: view · long: rotate views', 'short: language · long: background'],
    es: ['corto: vista · largo: alternar', 'corto: idioma · largo: fondo'] };
  function texts() {
    var l = document.documentElement.lang;
    document.querySelector('#kBoot span').textContent = TEXT[l][0]; document.querySelector('#kKey span').textContent = TEXT[l][1];
  }
  new MutationObserver(texts).observe(document.documentElement, { attributes: true, attributeFilter: ['lang'] });
  texts();
})();
