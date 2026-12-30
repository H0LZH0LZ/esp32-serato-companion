# esp32-serato-companion

[Deutsch](README.md) · [English](README.en.md) · Español

**[Página del proyecto con instalación en el navegador](https://h0lzh0lz.github.io/esp32-serato-companion/?lang=es)** · [Demo](https://h0lzh0lz.github.io/esp32-serato-companion/demo/?lang=es) · [Guía rápida (PDF)](docs/Guia-rapida.pdf)

> **Proyecto privado, no es un producto de Serato, Pioneer DJ ni AlphaTheta** y no tiene relación con ellos. Los nombres pertenecen a sus propietarios y solo describen con qué funciona el programa.

Una playlist para tus invitados, para Serato DJ Pro: un **LILYGO T-Display-S3** muestra un código QR, la canción que suena y el artista. Quien escanea el código entra en la wifi de la placa y ve allí todas las canciones que han sonado, con su portada.

| Pantalla | Página para los invitados |
|:---:|:---:|
| <img src="docs/readme/display-song.png" width="420" alt="Pantalla con código QR, título y artista"> | <img src="docs/img/playlist-handy.jpg" width="220" alt="Playlist en el móvil"> |

Todas las imágenes muestran canciones y portadas inventadas.

> **Estado:** el código de dibujo, la transferencia y la página están comprobados en un PC; el firmware **aún no se ha probado en la placa**.

## Funciones
Dos partes: la **pantalla ESP32** (`playlist_display/`) necesita el **programa auxiliar** (`laptop/`); el programa auxiliar funciona también sin pantalla.

- **Pantalla:** código QR, título y artista, portada, avance y tiempo restante, wifi propia, página con favoritas, tres idiomas. Títulos también en hebreo, árabe, chino, japonés y otras escrituras
- **Programa auxiliar para Serato y el Pioneer DDJ-S1:** reconoce lo que se oye de verdad, limpia los títulos, busca portadas, hace parpadear la tira de Needle Search al final de la canción, luz de reposo

| Portada | Solo el título |
|:---:|:---:|
| <img src="docs/readme/display-cover.png" width="380" alt="Pantalla con portada"> | <img src="docs/readme/display-gross.png" width="380" alt="Pantalla con título grande y tiempo restante"> |

## Cómo encaja todo
Serato → programa en el PC → cable USB → T-Display-S3 → wifi «Playlist» → móviles de los invitados

No hace falta wifi en el local. El PC necesita internet solo para portadas nuevas y para comparar los títulos. Los invitados solo pueden leer.

La playlist funciona además directamente en el PC, también con la placa conectada. El PC se queda en su propia red y nunca tiene que entrar en la wifi de la placa.

El PC debe sobre todo poner música: de la página, la wifi y la imagen se encarga la placa. El programa del PC trabaja en segundo plano y en la medición usó un 0,04 % de un núcleo del procesador, más unos 30 ms por canción nueva.

## Hardware
- **Pantalla:** LILYGO T-Display-S3 con LCD de 1,9" (no AMOLED, Pro ni Long) y un cable de datos USB-C al PC
- **Programa auxiliar:** Windows o Mac (experimental), Serato DJ Pro 4 o posterior. El aviso y la luz de reposo necesitan un Pioneer DDJ-S1; la playlist, no.

## Instalación
### Pantalla
Si el programa auxiliar ya está en marcha, **ciérralo** antes con el icono junto al reloj; si no, el puerto está ocupado. Después vuelve a iniciarlo desde el menú Inicio.
- **En el navegador (lo más fácil):** abre la [página del proyecto](https://h0lzh0lz.github.io/esp32-serato-companion/?lang=es#installation) en Chrome o Edge en un ordenador y haz clic en «Instalar firmware»
- **Arduino IDE:** descomprime [PlaylistDisplay.zip](https://h0lzh0lz.github.io/esp32-serato-companion/arduino/PlaylistDisplay.zip) y abre `PlaylistDisplay.ino`. Core «esp32 by Espressif» 3.3.x, biblioteca LovyanGFX 1.3.1, placa «LilyGo T-Display-S3», *USB CDC On Boot* activado
- **PlatformIO:** `pio run -t upload`

### Programa auxiliar (Windows)
1. Descarga y ejecuta **[SeratoCompanion-Setup.exe](https://h0lzh0lz.github.io/esp32-serato-companion/windows/SeratoCompanion-Setup.exe)**. No hacen falta Python ni permisos de administrador.
2. Si Windows avisa «Windows protegió su PC»: **Más información** → **Ejecutar de todas formas**. El aviso aparece porque el instalador no está firmado digitalmente. GitHub lo compila a la vista de todos a partir de este código.
3. Conecta la placa por USB y abre Serato. Todo lo demás ocurre solo, también tras desconectarla o instalar firmware nuevo.

- **Icono junto al reloj:** todos los [ajustes](#ajustes-del-programa-auxiliar), luz de reposo y cerrar. Para volver a iniciarlo: menú Inicio.
- **Actualizar:** ejecuta el instalador nuevo encima; se conservan títulos, portadas y ajustes.
- **Quitar:** en la configuración de Windows, en Aplicaciones. Tus datos y el registro están en `%LOCALAPPDATA%\Serato Companion`.
- **¿Lo usabas con Python?** Desactiva primero su arranque automático, ver [Iniciar el programa auxiliar desde el código](#iniciar-el-programa-auxiliar-desde-el-código). Para conservar títulos y portadas, copia el contenido de `privat/` en `%LOCALAPPDATA%\Serato Companion`.

### Programa auxiliar (Mac, experimental)
1. Mac con chip M: [Apple Silicon](https://github.com/H0LZH0LZ/esp32-serato-companion/releases/download/mac/Serato-Companion-Mac-Apple-Silicon.zip), Mac con Intel: [Intel](https://github.com/H0LZH0LZ/esp32-serato-companion/releases/download/mac/Serato-Companion-Mac-Intel.zip). Abre el ZIP y arrastra **Serato Companion** a la carpeta **Aplicaciones**.
2. Apple no ha verificado la app, por eso macOS la bloquea la primera vez. Después ve a **Ajustes del Sistema → Privacidad y seguridad** y elige abajo **Abrir igualmente**.
3. El icono está arriba a la derecha, en la barra de menús. Activa en su menú **Abrir al iniciar sesión**, conecta la placa por USB e inicia Serato.

**Qué funciona:** página de la playlist, pantalla, títulos y portadas. **Qué falta:** todo lo del DDJ-S1, el avance y el tiempo restante, y con ello el parpadeo al final de la canción. La canción que suena solo se sabe por el historial de Serato, por eso una nueva aparece tras un minuto aproximadamente. **Estado:** probado en los Mac de GitHub con un Serato simulado, nunca con un Serato o una placa reales. **Actualizar:** el menú muestra las versiones nuevas, se descargan a mano. **Quitar:** desactiva «Abrir al iniciar sesión», cierra la app y bórrala. Tus datos están en `~/Library/Application Support/Serato Companion`.

## Uso
- **Invitados:** escanear el código QR y conectarse. La playlist se abre sola; en algunos móviles, solo tras tocar «Iniciar sesión en la red».
- **¿La playlist no se abre sola?** Escribe `http://playlist.local/` o `http://192.168.4.1/` en el navegador; ambas se alternan junto al código QR.
- **Favoritas:** toca la estrella. La placa recuerda las favoritas de cada móvil, también hasta la noche siguiente. Para ello guarda solo una huella del identificador wifi. Si un móvil cambia su dirección wifi privada, empieza de cero. Se pueden llevar como archivo o correo, con enlaces a Spotify, Deezer, Apple Music, YouTube Music y Amazon Music. Los mismos enlaces aparecen como logos junto a cada canción y necesitan internet en el móvil.
- **Segunda pantalla:** el icono abajo a la derecha en la canción actual muestra portada, título, progreso y tiempo restante a pantalla completa. Se cierra con Esc. En el iPhone no funciona.
- **Parpadeo al final:** en los últimos 20 segundos la barra junto a la canción actual aparece y desaparece; a pantalla completa, la barra de avance. Los segundos se ajustan con «Aviso de final de canción», donde también se puede apagar.
- **Zoom:** en el menú ☰ se puede hacer la página más pequeña o más grande en PC y tableta, del 70 al 150 %.
- **Pantalla de inicio:** el menú ☰ de la página explica en «Añadir a la pantalla de inicio» cómo poner el icono en un iPhone o Android. Solo funciona en la wifi de la placa.
- **BOOT corto:** vista siguiente: alternando, código QR con título, portada con título, solo el título en grande con avance y tiempo restante
- **KEY largo o doble:** fondo negro, gris, blanco y vuelta pasando por gris. Sobre negro y gris, el código QR es blanco. Si un móvil antiguo no lo lee, usa el fondo blanco.
- **BOOT largo o doble:** volver a alternar
- **KEY corto:** idioma de la pantalla: inglés (normal), alemán o español
- **Página web:** en inglés; en el menú se puede cambiar a alemán o español. En horizontal, a la izquierda están la canción actual, la pantalla y las favoritas; a la derecha, el historial. En vertical, la canción actual se queda arriba como una barra fina al desplazarse.

### Ajustes del programa auxiliar
Un clic en el **icono de la playlist junto al reloj** abre el menú. El icono late en el mismo momento que C.F. REV en el DDJ-S1 mientras el programa trabaja, y se queda quieto, gris y con un signo de pausa, mientras espera a Serato. Si no lo ves, está detrás de la flecha **^** y se puede arrastrar desde allí junto al reloj.

| Punto del menú | Elección | Normal |
|---|---|---|
| Aviso de final de canción | desactivado, de 10 a 60 segundos antes | 20 s |
| Luz de reposo | desactivada, tras 1 a 30 minutos | 3 min |
| Pantalla | automático o un puerto fijo (gris mientras solo haya uno) | automático |
| Idioma | como Windows, alemán, inglés, español | como Windows |
| Títulos y portadas online | sí o no | sí |
| Los platos parpadean | sí o no | no |
| C.F. REV parpadea | sí o no | sí |
| Buscar actualizaciones | sí o no (en gris si «Títulos y portadas online» está desactivado) | sí |
| Instalar actualización … | solo aparece si hay una versión nueva y solo funciona con Serato cerrado | |
| Iniciar reposo ahora | | |
| Abrir playlist | en el navegador como en el móvil, siempre directamente del PC, con o sin placa. La dirección `http://127.0.0.1:8322/` no cambia nunca y sirve como marcador. Con Serato cerrado muestra «Esperando la conexión con Serato DJ Pro» y la última playlist | |

Los cambios se aplican enseguida; el programa se reinicia un momento para ello.

**Actualizaciones:** El programa busca una versión nueva en GitHub como mucho una vez al día y nunca con Serato en marcha. Solo se instala cuando haces clic; los títulos, las portadas y los ajustes se conservan. Si algo falla, sigue funcionando la versión anterior. No se envía nada sobre ti; GitHub solo ve tu dirección IP, como en cualquier visita a una página. El programa comprueba que el archivo esté completo; no está firmado digitalmente. El firmware de la placa no cambia.

## Qué canciones aparecen
- Cuenta lo que se oye de verdad: el programa reconoce los decks en marcha por la posición en Serato y escucha PLAY, los faders de canal y el crossfader. Las canciones anteriores vienen del historial de Serato.
- Si solo suena una canción, aparece a los 5 segundos. Si aún suena otra, tarda un minuto y la anterior tiene que haber callado (pausa, final o fader cerrado). Entre dos canciones se mantiene la última hasta que entra la nueva; sin una nueva, 30 segundos.
- No aparecen las canciones solo cargadas, tocadas un momento o escuchadas con el fader cerrado.
- El programa conoce la posición de un fader solo después de moverlo una vez. Hasta entonces lo considera abierto.
- Tras cuatro horas sin una canción nueva empieza otra playlist.
- **Estado:** comprobado con Serato en marcha; la mezcla con faders, solo en pruebas.

## Títulos y portadas
- Desaparecen tus propios comentarios, como «- schnell», y restos como «(Official Music Video)», «Visualizer», «(Letra)» o «- Topic». Solo cambia lo que se muestra, no tus archivos de música.
- Si falta el artista o solo figura el nombre de un canal, el programa intenta leerlo del título.
- **Remixes:** el DJ aparece junto al título y al artista. Si solo se encuentra el original, no se muestra portada, para que nunca salga una equivocada.
- El título y el artista se comparan con Deezer y Apple Music y se toman de allí, junto con la portada. Mejor una coincidencia segura: título, artista y duración iguales. Si no, la más parecida cuyo título esté contenido en el tuyo. Si tampoco la hay, la canción aparece con tu título ya limpio y sin portada.
- El título ocupa siempre una línea y el artista dos como máximo. Lo que no cabe se desplaza, tanto en la pantalla como en la página. En el historial y las favoritas todo va en una línea con «…», que se desplaza al señalarla con el ratón o tocarla.
- **Otras escrituras:** los caracteres que la pantalla no conoce los dibuja el PC con las letras de Windows y los envía como imagen. Aún sin probar en la placa.
- Si la canción que suena no tiene portada, en la pantalla baila en su lugar un ecualizador grande.
- Los invitados activan o desactivan las portadas en el menú de la página.
- A la búsqueda solo se envían título y artista. Los resultados se guardan en el PC y cada canción se busca una sola vez.
- Totalmente sin internet: desactívalo en los [ajustes](#ajustes-del-programa-auxiliar)

## Aviso de final de canción (Pioneer DDJ-S1)
- Desde 20 segundos antes del final, la tira de Needle Search parpadea al ritmo del borde del plato en Serato.
- Para ello, el programa lee en la pantalla ese borde y la marca de posición, con dos decks en la vista «Horizontal».
- **Serato minimizado o tapado:** el aviso llega igualmente; la tira parpadea entonces a su propio ritmo. Una ventana tapada se lee sin que cambie nada en la pantalla. Con Serato minimizado, el programa sigue contando desde la última posición y escucha el controlador.
- **Aparición breve:** si Serato está minimizado y la posición es desconocida, o dudosa tras hot cues y loops, Serato aparece entre un cuarto de segundo y un segundo. Solo ocurre si nadie ha usado ratón, teclado ni pantalla táctil durante tres segundos.
- **Si el PC se está usando,** la tira pide una mirada: tres parpadeos lentos cada 20 segundos, o un parpadeo lento en el final estimado. Basta con abrir Serato un momento.
- Si quieres, los platos parpadean también, ver [ajustes](#ajustes-del-programa-auxiliar).
- Si el borde no se puede leer o el aviso está desactivado en Serato, la tira parpadea a su propio ritmo según la marca de posición.
- Otro tiempo o desactivarlo: en los [ajustes](#ajustes-del-programa-auxiliar)
- **Estado:** confirmado en el DDJ-S1 con Serato visible, izquierda y derecha. Minimizado: solo en pruebas.

## Luz de reposo (Pioneer DDJ-S1)
- Si durante 3 minutos no suena nada y nadie toca el controlador, empieza una luz tranquila: un punto va y viene por la tira de Needle Search, los hot cues lo acompañan, las flechas del fader de tempo indican la dirección, los botones CUE de los auriculares parpadean al compás, los platos muestran cuatro arcos fijos y PLAY y CUE quedan encendidos.
- Termina en cuanto alguien toca el controlador o suena una canción.
- **Iniciarla ya:** icono junto al reloj → **Iniciar reposo ahora**, también en el menú Inicio
- Otra espera o desactivarla: en los [ajustes](#ajustes-del-programa-auxiliar)
- **Estado:** confirmado en el DDJ-S1: aspecto, inicio automático y despertar girando un poco un plato.
- **Después** las luces vuelven a ser correctas: el programa restaura hot cues, Needle Search y platos, y no toca ningún otro botón (loops, SYNC, VINYL, efectos). Lee en el archivo de música qué hot cues tiene una canción. Los hot cues puestos con el ratón en Serato pueden faltar hasta pulsar SHIFT. Confirmado en el aparato.
- MASTER LEVEL y los dos mandos de auriculares no la despiertan: no envían nada al PC.

## ¿Está en marcha el programa?
- La luz de **C.F. REV** del DDJ-S1 parpadea mientras el programa trabaja: en reposo, junto con los botones CUE de los auriculares; si no, la mitad de veces. Si se cuelga o falla, la luz se apaga a los pocos segundos.
- Si el interruptor C.F. REV está activado, la luz queda fija. Desactivar: en los [ajustes](#ajustes-del-programa-auxiliar)
- **Estado:** parpadeo y ritmo confirmados en el DDJ-S1; la prioridad del interruptor, solo en pruebas.

## Límites
- Como máximo diez móviles a la vez en la wifi de la placa. Quien se va durante un minuto deja sitio.
- La placa conserva las portadas de las últimas 250 canciones, unas doce horas. Seis horas ocupan cerca de 1 de los 8 MB.

## Probarlo sin placa
- **En el navegador:** [demo](https://h0lzh0lz.github.io/esp32-serato-companion/demo/?lang=es) con canciones inventadas, sin Serato y sin instalar nada
- **Con el código y Python:** doble clic en `laptop/simulator.bat`; el navegador muestra la playlist como en el móvil y, en «Pantalla», la placa con sus dos botones, con las canciones reales de Serato o, con `--beispiel`, inventadas.
- Funciona con el código real de dibujo y USB del firmware; para ello hace falta `g++` (por ejemplo, de Dev-Cpp). La wifi y el chip no están incluidos.
- Solo accesible desde este PC.

## Cómo funciona
- Serato guarda el historial en `%LOCALAPPDATA%\Serato\Library\master.sqlite`. El programa solo lee y abre siempre una copia.

## Solución de problemas
| Problema | Solución |
|---|---|
| No aparece ningún puerto | Mantén BOOT, toca RST, suelta BOOT. Si no, prueba otro cable USB: algunos solo cargan. |
| La pantalla no muestra ninguna canción | ¿Está en marcha el programa auxiliar? Los mensajes están en `%LOCALAPPDATA%\Serato Companion\protokoll.txt`. |
| El móvil no lee el código QR | Mantén pulsado KEY hasta que el fondo sea blanco |
| La playlist no se abre | Desactiva un momento los datos móviles y escribe `http://192.168.4.1/` |
| No hay aviso de final de canción | Muestra Serato con dos decks en la vista «Horizontal» |

## Compilarlo tú mismo
- Pruebas sin placa y sin Serato: `bash tests/run.sh`; en Windows, además, `python laptop/tests/test_trackende.py`
- Página del proyecto y demo: `pip install platformio==6.1.18 ziglang==0.15.2`, después `bash tools/build_web.sh` (`NO_FIRMWARE=1` omite el firmware) y `node tests/test_web.js site`
- Tras cambios en `web/playlist.html` o en el nombre de la wifi: `python tools/make_assets.py`; para nuevas imágenes de la página, `python tools/make_page_images.py`
- Tras cambios en el código de dibujo: `bash tools/build_wasm.sh` compila la pantalla para el navegador. GitHub lo hace solo con cada push.
- Instalador para Windows: `pip install pyinstaller==6.22.3`, [Inno Setup 6](https://jrsoftware.org/isinfo.php) y después `installer/bauen.ps1`
- GitHub Actions comprueba y compila en cada push a `main` y publica la página del proyecto.

### Iniciar el programa auxiliar desde el código
Solo para tus propios cambios; si no, basta con el instalador. Hace falta [Python](https://www.python.org/downloads/windows/) 3.12 o posterior, sin más paquetes. Cierra antes el programa instalado con el icono junto al reloj.
- **Iniciar:** `laptop/start.bat`, con las opciones detrás, por ejemplo `laptop/start.bat --warnung 30 --pause 5 --mit-ring --ohne-internet --ohne-zeichen`. `--help` las muestra todas. Luz de reposo: `laptop/standby.bat`
- **Arranque automático:** clic derecho en `laptop/autostart.ps1`, «Ejecutar con PowerShell». Desactivar: `powershell -ExecutionPolicy Bypass -File laptop/autostart.ps1 -Aus`
- Los títulos, las portadas y el registro están entonces en `privat/`.

## Origen y licencias
- Pines de la pantalla, botones y lienzo: proyectos propios `esp32-claude-usage` y `esp32-mini-cpu` (MIT)
- [LovyanGFX](https://github.com/lovyan03/LovyanGFX) (FreeBSD), lector de JPEG [TJpgDec](http://elm-chan.org/fsw/tjpgd/00index.html) de ChaN en la versión de LovyanGFX (`playlist_display/tjpgd.c`), letra Raleway (SIL OFL 1.1, `tools/fonts/Raleway-OFL.txt`)
- Pista sobre la ubicación del historial: [serato-connect](https://github.com/chrisle/serato-connect) (MIT), sin usar su código
- Títulos y portadas: búsqueda de Deezer y Apple (iTunes). Las portadas pertenecen a los titulares de sus derechos y no están en el repositorio.
- **Apple permite usar las portadas de su búsqueda solo para promocionar contenido de su tienda.** Antes de un evento público, comprueba tú mismo si puedes mostrarlas, o desactiva «Títulos y portadas online» en los ajustes.
- Página del proyecto, instalación en el navegador y compilación: proyectos propios `esp32-retro-clock` y `esp32-mini-cpu` (MIT), [ESP Web Tools](https://github.com/esphome/esp-web-tools) (Apache 2.0, `web/ewt/`)
- Instalador: [Python](https://www.python.org/) (licencia PSF), [PyInstaller](https://pyinstaller.org/) (GPL con excepción para programas compilados), [Inno Setup](https://jrsoftware.org/isinfo.php)
- Este proyecto: [MIT](LICENSE)
- Serato, Pioneer DJ, AlphaTheta, Spotify, Deezer, Apple Music, YouTube Music y Amazon Music son marcas de sus propietarios. El proyecto no tiene relación con ninguno de ellos.

Notas del proyecto (en alemán): [`STARTAUFTRAG.md`](STARTAUFTRAG.md); señales del controlador (en alemán): [`docs/DDJ-S1-Signale.md`](docs/DDJ-S1-Signale.md)
