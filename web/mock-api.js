/* Demo: beantwortet die Anfragen der Playlist-Seite im Browser (statt playlist_display.ino).
   Die Liste kommt aus dem Code der Firmware, der in der Demo-Seite darüber läuft. */
(function () {
  var q = new URLSearchParams(location.search), fresh = q.has('vorschau'), real = window.fetch, favorites = '';
  if (window.parent === window && !q.has('allein')) { location.replace('../' + location.search); }
  /* Alle Seiten auf h0lzh0lz.github.io teilen sich einen Speicher, darum mit Vorsatz. In der Vorschau wird nichts gelesen oder gespeichert. */
  window.demoStorage = {
    getItem: function (k) { return fresh ? null : localStorage.getItem('seratocompanion.playlist.' + k); },
    setItem: function (k, v) { if (!fresh) { localStorage.setItem('seratocompanion.playlist.' + k, v); } }
  };
  window.fetch = function (url, o) {
    if (url === 'api/liste') {
      var view = window.parent.view;
      if (!view) { return Promise.reject(new Error('Demo')); }
      return view.ready.then(function () { return new Response(view.list()); });
    }
    if (url === 'api/favoriten') {
      if (o && o.method === 'POST') { favorites = o.body; }
      return Promise.resolve(new Response(favorites && favorites !== '[]' ? favorites : null, { status: favorites && favorites !== '[]' ? 200 : 204 }));
    }
    return real.apply(this, arguments);
  };
})();
