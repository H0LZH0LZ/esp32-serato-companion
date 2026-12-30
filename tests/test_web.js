// Prüft Projektseite und Demo in Chromium: Handy und PC, hell und dunkel, Deutsch, Englisch und Spanisch.
//
//   NO_FIRMWARE=1 bash tools/build_web.sh site && node tests/test_web.js site [ordner für Bilder]      braucht Playwright
//   node tests/test_web.js site --doku      erneuert docs/img/playlist-handy.jpg und playlist-tv.jpg (nur erfundene Songs)
const { chromium } = require('playwright');
const http = require('http'), fs = require('fs'), path = require('path');
const site = path.resolve(process.argv[2] || 'site'), out = process.argv[3], doku = out === '--doku';
const types = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.json': 'application/json', '.jpg': 'image/jpeg', '.png': 'image/png', '.woff2': 'font/woff2', '.wasm': 'application/wasm' };
let bad = 0;
const check = (ok, what) => { if (!ok) { bad++; console.log('FEHLER: ' + what); } };

(async () => {
  const server = http.createServer((q, r) => {
    let f = path.join(site, decodeURIComponent(q.url.split('?')[0])); if (f.endsWith('/')) f += 'index.html';
    if (!f.startsWith(site) || !fs.existsSync(f)) { r.writeHead(404); return r.end(); }
    r.writeHead(200, { 'Content-Type': types[path.extname(f)] || 'application/octet-stream' }); fs.createReadStream(f).pipe(r);
  }).listen(0);
  const base = `http://localhost:${server.address().port}/`;
  const browser = await chromium.launch();
  const open = async (url, o, vorher) => {
    const c = await browser.newContext(o), p = await c.newPage(); p.bad = []; if (vorher) await p.addInitScript(vorher);
    p.on('pageerror', e => p.bad.push(e.message)); p.on('console', m => m.type() === 'error' && p.bad.push(m.text()));
    p.on('response', r => r.status() >= 400 && p.bad.push(r.status() + ' ' + r.url()));
    await c.route(u => !u.href.startsWith(base) && !/^(data|blob):/.test(u.href), r => { p.bad.push('fremde Adresse: ' + r.request().url()); r.abort(); });
    await p.goto(base + url); return p;
  };
  const pixels = p => p.evaluate(() => { const c = document.querySelector('#lcd'), d = c.getContext('2d').getImageData(0, 0, 320, 170).data; let h = 0; for (let i = 0; i < d.length; i += 4) h = (h * 31 + d[i] + d[i + 1] * 3 + d[i + 2] * 7) >>> 0; return h; });

  if (doku) {
    for (const [name, w, h] of [['handy', 390, 844], ['tv', 1280, 720]]) {
      const p = await open('demo/?lang=de', { viewport: { width: 1300, height: 900 }, colorScheme: 'dark', deviceScaleFactor: name === 'handy' ? 2 : 1 });
      await p.waitForFunction(() => document.querySelector('#liste li'));
      for (let i = 0; i < 3; i++) await p.evaluate(() => { demo.next(); return laden(); });
      await p.setViewportSize({ width: w, height: h });
      await p.locator('#liste li').nth(5).waitFor(); await p.waitForTimeout(4500);
      await p.screenshot({ path: path.join(__dirname, '../docs/img/playlist-' + name + '.jpg'), quality: 88, type: 'jpeg' });
    }
  } else {
    const jobs = [];
    for (const lang of ['de', 'en', 'es']) for (const colorScheme of ['light', 'dark']) for (const [size, width, height] of [['handy', 390, 844], ['pc', 1366, 900]]) jobs.push(async () => {
      const id = `${lang}-${colorScheme}-${size}`, o = { viewport: { width, height }, colorScheme };
      let p = await open('?lang=' + lang, o); await p.waitForTimeout(1200);
      check(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), id + ' Projektseite zu breit');
      check(await p.evaluate(l => document.documentElement.lang === l, lang), id + ' Sprache');
      check(await p.evaluate(() => [...document.querySelectorAll('.shows canvas')].every(c => new Set(c.getContext('2d').getImageData(0, 0, 320, 170).data).size > 2)), id + ' Anzeige leer');
      const mixed = await p.evaluate(l => [...document.querySelectorAll('[data-l]')].filter(e => (e.dataset.l === l) !== (getComputedStyle(e).display !== 'none')).length, lang);
      check(!mixed, id + ' Texte in falscher Sprache: ' + mixed);
      const count = await p.evaluate(() => ['de', 'en', 'es'].map(l => document.querySelectorAll(`[data-l=${l}]`).length));
      check(new Set(count).size === 1, id + ' fehlende Übersetzung ' + count);
      const dead = await p.evaluate(() => [...document.querySelectorAll('a[href^="#"]')].filter(a => !document.getElementById(a.getAttribute('href').slice(1))).map(a => a.getAttribute('href')));
      check(!dead.length, id + ' tote Sprünge ' + dead);
      const small = await p.evaluate(() => [...document.querySelectorAll('button,select,a.row')].filter(b => b.offsetParent && b.getBoundingClientRect().height < 34).map(b => b.id || b.textContent));
      check(!small.length, id + ' kleine Tippflächen ' + small);
      check(!p.bad.length, id + ' Projektseite: ' + p.bad);
      if (out) { await p.screenshot({ path: `${out}/seite-${id}.png`, fullPage: true }); }
      await p.context().close();

      p = await open('demo/?lang=' + lang, o);
      const list = p;
      await list.locator('#liste li').first().waitFor({ timeout: 8000 });
      check(await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth), id + ' Demo zu breit');
      const dienste = await p.evaluate(() => [...document.querySelectorAll('#jetzt .dienste a')].map(a => a.title).join());
      check(dienste === 'Spotify,Deezer,Apple Music,YouTube Music,Amazon Music', id + ' Anbieter ' + dienste);
      const mitte = await p.evaluate(() => ['#jetzt .dienste svg', '#gross .weit'].map(q => { const b = document.querySelector(q).getBoundingClientRect(); return b.top + b.height / 2; }));
      check(Math.abs(mitte[0] - mitte[1]) < 1, id + ' Vollbild-Symbol nicht auf Höhe der Anbieter ' + mitte);
      const hoehen = () => p.evaluate(() => [...document.querySelectorAll('#jetzt,#liste li,#meineliste li')].map(e => Math.round(e.getBoundingClientRect().height)).join());
      const vorher = await hoehen(); await p.evaluate(() => { $('bilder').value = 'aus'; $('bilder').onchange({ target: $('bilder') }); }); await p.waitForTimeout(200);
      const nachher = await hoehen(); check(vorher === nachher && await p.evaluate(() => $('cover').hidden), id + ' Cover aus ändert Höhen ' + vorher + ' / ' + nachher);
      await p.evaluate(() => { $('bilder').value = 'an'; $('bilder').onchange({ target: $('bilder') }); }); await p.waitForTimeout(200);
      await p.evaluate(() => { document.querySelectorAll('details:not(#display)').forEach(d => d.open = true); });
      const masse = l => p.evaluate(l => { $('lang').onchange({ target: { value: l } }); $('tipp').hidden = false; return [document.documentElement.scrollHeight, ...[...document.querySelectorAll('main,#nav section,#nav label,#mit,.hinweis,summary')].map(e => Math.round(e.getBoundingClientRect().height))].join(); }, l);
      const jeSprache = []; for (const l of ['de', 'en', 'es', lang]) jeSprache.push(await masse(l));
      check(new Set(jeSprache).size === 1, id + ' springt beim Sprachwechsel ' + jeSprache.join(' / '));
      await p.evaluate(() => { document.querySelectorAll('.geraet,#meine').forEach(d => d.open = false); zeichne(); });
      await p.click('#gross'); await p.waitForTimeout(700);
      const lz = await p.evaluate(() => { const alt = daten; daten = { ...alt, laufend: null, getrennt: true }; zeichneZeit(); const z = $('zeit'), r = [z.hidden, z.textContent, z.classList.contains('platzhalter')]; daten = alt; zeichneZeit(); return [...r, z.classList.contains('platzhalter')].join(); });
      check(lz === 'false,0:000:00,true,false', id + ' leere Zeitleiste ' + lz);
      const voll = await p.evaluate(() => { const j = $('jetzt'); return [gross() && document.querySelector('#marke span').offsetWidth < 2 && document.querySelector('#marke .eq').offsetHeight > 20, $('zeit').textContent, j.scrollHeight <= j.clientHeight, getComputedStyle($('jetztmehr')).display]; });
      check(voll[0] && /^\d:\d\d\u2212\d:\d\d$/.test(voll[1]) && voll[2] && voll[3] === 'none', id + ' Vollbild ' + voll);
      if (out) await p.screenshot({ path: `${out}/voll-${id}.png` });
      await p.evaluate(() => document.exitFullscreen()); await p.waitForTimeout(300);
      const title = await list.locator('#titel').textContent();
      check(title === 'Canción de Prueba', id + ' Titel ' + title);
      const zeilen = await p.evaluate(() => {                 // wie auf dem Display: Titel einzeilig, Interpret höchstens zweizeilig, Rest läuft durch
        const d = daten, lang = 'Ein sehr langer Titel, der niemals in eine Zeile passt (Extended Club Remix)', hoch = e => Math.round($(e).offsetHeight / parseFloat(getComputedStyle($(e)).lineHeight));
        const mass = (titel, interpret) => { daten = { laufend: { ...d.laufend, titel, interpret }, gespielt: [{ ...d.laufend, titel: lang.repeat(4), interpret: lang.repeat(4) }] }; zeichne(); return [hoch('titel'), hoch('interpret') < 3, laeufe.length, document.documentElement.scrollWidth <= innerWidth]; };
        const r = [mass('Kurz', 'B'), mass(lang, 'B'), mass('Kurz', lang.repeat(4)), mass(lang, lang.repeat(4))], b = document.querySelector('#liste b'), verlauf = b.offsetHeight < 2 * parseFloat(getComputedStyle(b).lineHeight) && !b.classList.contains('lauf') && (zeigen(b.parentNode), b.classList.contains('lauf'));
        daten = d; zeichne(); return JSON.stringify([...r, verlauf]); });
      check(zeilen === '[[1,true,0,true],[1,true,1,true],[1,true,1,true],[1,true,2,true],true]', id + ' Zeilen ' + zeilen);
      check(await list.locator('#cover').evaluate(i => i.complete && i.naturalWidth === 160), id + ' Cover fehlt');
      check(await p.evaluate(() => !$('display').open && !brettKommt && $('display').compareDocumentPosition($('meine')) === 4), id + ' Display nicht eingeklappt über den Favoriten');
      const spalten = await p.evaluate(() => { const x = i => Math.round($(i).getBoundingClientRect().left); return [x('display') === x('links'), x('verlauf') > x('links') + 200, $('links').contains($('meine')), $('links').contains($('verlauf')), [['links', $('verlauf').parentNode], ['jetzt', $('verlauf')], ['display', $('verlauf')]].every(([a, b]) => Math.abs($(a).offsetWidth - b.offsetWidth) < 2)].join(); });
      check(spalten === `true,${size === 'pc'},true,false,true`, id + ' Spalten ' + spalten);
      const weg = await p.evaluate(async () => {               // ohne Verbindung: Platzhalter, Hinweis links, letzter Song im Verlauf; danach wieder normal
        const echt = window.fetch, titel = $('titel').textContent, n = daten.gespielt.length, r = [];
        window.fetch = () => Promise.reject(1); await laden(); r.push($('titel').textContent === titel && $('weg').hidden);
        await laden(); r.push($('titel').textContent.startsWith('Lorem Ipsum') && !$('weg').hidden && $('links').contains($('weg')) && $('tabbild').href === TABPAUSE);
        r.push(daten.gespielt.length === n + 1 && document.querySelector('#liste b').textContent === titel, $('titelstern').children.length === 0);
        window.fetch = echt; await laden(); r.push($('titel').textContent === titel && $('weg').hidden && daten.gespielt.length === n && $('tabbild').href === TAB); return r.join(); });
      check(weg === 'true,true,true,true,true', id + ' ohne Verbindung ' + weg);
      const ende = await p.evaluate(async () => {              // Blinken kurz vor dem Ende, danach wieder ruhig
        const da = () => { endeNah(); return $('jetzt').classList.contains('ende'); }, r = [];
        demo.ende(60); await laden(); ortUm = 0; await stelle(); r.push(da());
        demo.ende(12); ortUm = 0; await stelle(); r.push(da());
        daten.laufend.warnung = 0; r.push(da()); delete daten.laufend.warnung;
        demo.next(); await laden(); r.push(da()); return r.join(); });
      check(ende === 'false,true,false,false', id + ' Blinken am Ende ' + ende);
      const zoomt = await p.evaluate(() => { const b = () => $('marke').getBoundingClientRect().height, vorher = b(), r = [];
        for (const z of ['70', '150']) { zoome(z); r.push(z > 100 === b() > vorher, document.documentElement.scrollWidth <= innerWidth); }
        zoome('100'); return [...r, b() === vorher].join(); });
      const zoomda = await p.evaluate(() => !$('zoomfeld').hidden);       // am Handy kein Zoom
      check(zoomda === (size !== 'handy') && zoomt === (zoomda ? 'true,true,true,true,true' : 'true,true,false,true,true'), id + ' Zoom ' + zoomda + ' ' + zoomt);
      if (size === 'handy') {
        const luecken = await p.evaluate(() => { const auf = ['display', 'meine', 'verlauf'].map(i => $(i)), vorher = auf.map(d => [d.hidden, d.open]); auf.forEach(d => { d.hidden = false; d.open = false; });
          const y = auf.map(d => d.getBoundingClientRect()), r = [y[1].top - y[0].bottom, y[2].top - y[1].bottom].map(Math.round).join(); auf.forEach((d, i) => { [d.hidden, d.open] = vorher[i]; }); return r; });
        check(new Set(luecken.split(',')).size === 1, id + ' ungleiche Abstände ' + luecken);
        await p.evaluate(() => scrollTo(0, 9999)); await p.waitForTimeout(500);
        check(await p.evaluate(() => $('mini').classList.contains('da') && $('mini').textContent.startsWith($('titel').textContent)), id + ' Leiste mit dem laufenden Song fehlt');
        await p.evaluate(() => scrollTo(0, 0)); await p.waitForTimeout(500);
        check(await p.evaluate(() => !$('mini').classList.contains('da')), id + ' Leiste bleibt oben stehen');
      }
      if (size === 'pc') check(await p.evaluate(() => {        // die Scrollleiste darf beim Aufklappen nichts verschieben
        return [['display', 'jetzt'], ['verlauf', 'verlauf']].every(([wer, breit]) => {
          const d = $(wer), war = d.open, r = [false, true].map(auf => { d.open = auf; return $(breit).getBoundingClientRect().width; });
          d.open = war; return r[0] === r[1]; }); }), id + ' Scrollleiste verschiebt eine Spalte');
      if (size === 'pc') check(await p.evaluate(() => document.documentElement.scrollHeight <= innerHeight && ['links', 'verlauf'].every(i => getComputedStyle(i === 'links' ? $(i) : $(i).parentNode).overflowY === 'auto')), id + ' Spalten rollen nicht getrennt');
      await p.click('#display summary'); await p.waitForFunction(() => brett, null, { timeout: 8000 }); await p.waitForTimeout(900);
      const views = [await pixels(p)];
      for (let i = 0; i < 3; i++) { await p.click('.cap[data-key=boot]'); await p.waitForTimeout(450); views.push(await pixels(p)); }
      check(new Set(views).size === 4, id + ' BOOT wechselt die Ansicht nicht');
      const bar = () => p.evaluate(() => { const d = document.querySelector('#lcd').getContext('2d').getImageData(0, 130, 320, 40).data; let n = 0; for (let i = 0; i < d.length; i += 4) if (d[i] > 90) n++; return n; });
      await p.waitForTimeout(2300); check(await bar() > 200, id + ' Zeitanzeige fehlt in der Textansicht');
      const before = await pixels(p); await p.locator('.cap[data-key=key]').dispatchEvent('pointerdown'); await p.waitForTimeout(800); await p.locator('.cap[data-key=key]').dispatchEvent('pointerup'); await p.waitForTimeout(100);
      check(before !== await pixels(p), id + ' KEY lang ändert den Hintergrund nicht');
      await list.locator('#menuBtn').click();
      await p.waitForTimeout(350);
      check(await list.locator('.adresse').count() === 2 && await list.locator('[data-t=startnur]').isVisible(), id + ' Startbildschirm: Adresse und Hinweis fehlen');
      const zu = await p.evaluate(() => [...document.querySelectorAll('#start .geraet')].map(d => d.dataset.geraet + d.open).join());
      check(zu === 'androidfalse,iosfalse,pcfalse', id + ' Geräte ' + zu);
      await list.locator('.geraet summary').first().click();
      const start = await p.evaluate(async () => { const g = [...document.querySelectorAll('#start [data-geraet]')].map(e => e.dataset.geraet), i = await fetch('icon.png'), m = await (await fetch('playlist.webmanifest')).json(); return [g.length, i.headers.get('content-type'), m.name, document.querySelector('#nav').scrollWidth <= document.querySelector('#nav').clientWidth, document.querySelector('.adresse').textContent]; });
      check(start[0] === 3 && start[1] === 'image/png' && start[2] === 'Playlist' && start[3] && start[4].endsWith('/demo/'), id + ' Startbildschirm ' + start);
      if (out) await p.screenshot({ path: `${out}/menue-${id}.png` });
      await p.keyboard.press('Escape'); await p.waitForTimeout(350);
      await list.locator('.stern').first().click();
      check(await list.locator('#meine').isVisible(), id + ' Favorit fehlt');
      // E-Mail: Links bleiben auch dann heil, wenn eine Mail-App doppelt entschlüsselt und alle Umbrüche verschluckt
      const mail = await p.evaluate(() => { const alt = meine; meine = [{ titel: '100% Größer (Remix) + Übermut', interpret: 'Muster & Söhne', cover: '' }, ...alt]; zeichneMeine(); const h = $('mail').href; meine = alt; zeichneMeine(); return h; });
      const body = decodeURIComponent(mail.split('&body=')[1]), twice = decodeURIComponent(decodeURIComponent(mail.slice(7))).split('&body=')[1].replace(/\s+/g, ' ');
      check(mail.split('&').length === 2 && !/[&%]/.test(body), id + ' E-Mail: gefährliche Zeichen');
      const urls = t => t.match(/https:\S+/g) || [];
      check(urls(twice).length === 10 && urls(twice).every(u => /^https:[a-z.\/?=]+[A-Za-z0-9-]+$/.test(u)) && urls(body).join() === urls(twice).join(), id + ' E-Mail: Links ' + urls(twice));
      const zuTonne = await list.locator('#loeschen').isVisible(); await list.locator('#meinetitel').click();
      check(!zuTonne && await list.locator('#loeschen').isVisible(), id + ' Mülltonne nur bei aufgeklappten Favoriten'); const [load] = await Promise.all([p.waitForEvent('download'), list.locator('#datei').click()]);
      const file = load.suggestedFilename(), m = /^([a-z]+)-(\d{4})-(\d\d)-(\d\d)_(\d\d)-(\d\d)-(\d\d)\.html$/.exec(file) || [];
      check(m[1] === { de: 'favoriten', en: 'favorites', es: 'favoritas' }[lang] && Math.abs(new Date(m[2], m[3] - 1, m[4], m[5], m[6], m[7]) - Date.now()) < 5000, id + ' Dateiname ' + file);
      check(fs.readFileSync(await load.path(), 'utf8').includes('</h1><p>'), id + ' Datum in der Datei');
      await p.evaluate(() => demo.next()); await list.locator('#titel', { hasText: 'Fake It Slow' }).waitFor({ timeout: 7000 }).catch(() => check(false, id + ' nächster Song'));
      check(!p.bad.length, id + ' Demo: ' + p.bad);
      const extra = await p.evaluate(() => { const b = document.querySelector('#display'); return [b.querySelectorAll('button').length, ...[...document.querySelectorAll('body>*:not(script)')].map(e => e.id || e.localName)].join(); });
      check(/^© Christian Holz · .*MIT/.test(await p.locator('footer').textContent()), id + ' Fußzeile');
      check(extra === '2,h1,nav,shade,mini,main,footer', id + ' Demo zeigt mehr als Display, Tasten und Seite ' + extra);
      if (out) await p.screenshot({ path: `${out}/demo-${id}.png`, fullPage: true });
      await p.context().close();
    });
    jobs.push(async () => {      // Vorschau der Übersichtsseite: liest und speichert nichts
      const p = await open('demo/?lang=en&vorschau', { viewport: { width: 390, height: 844 } });
      await p.locator('#liste li').first().waitFor();
      check(await p.locator('canvas#lcd').count() === 1 && await p.evaluate(() => localStorage.length === 0), 'Vorschau speichert etwas');
      check(!p.bad.length, 'Vorschau: ' + p.bad); await p.context().close();
    });
    for (const url of ['?lang=de', 'demo/?lang=de']) jobs.push(async () => {      // Wächst der Speicher der Anzeige mitten in einem Aufruf, muss sie weiterlaufen
      const p = await open(url, { viewport: { width: 1366, height: 900 } }, () => {
        const echt = WebAssembly.instantiate; window.gewachsen = 0;
        WebAssembly.instantiate = async (...a) => {
          const r = await echt.apply(WebAssembly, a), exports = { ...r.instance.exports };
          for (const k of ['frame', 'usb', 'buffer']) { const f = exports[k]; exports[k] = (...z) => { if (gewachsen < 200) { gewachsen++; exports.memory.grow(1); } return f(...z); }; }
          return { instance: { exports } };
        };
      });
      if (url.startsWith('demo')) await p.click('#display summary');
      else await p.locator('.shows canvas').first().scrollIntoViewIfNeeded();
      await p.waitForFunction(() => gewachsen > 20, null, { timeout: 8000 }); await p.waitForTimeout(500);
      check(!p.bad.length, 'Speicher wächst, ' + url + ': ' + [...new Set(p.bad)]); await p.context().close();
    });
    for (let i = 0; i < jobs.length; i += 3) await Promise.all(jobs.slice(i, i + 3).map(j => j().catch(e => check(false, e.message.split('\n')[0]))));
    console.log(bad ? bad + ' Fehler' : 'Webseiten in Ordnung');
  }
  await browser.close(); server.close(); process.exit(bad ? 1 : 0);
})();
