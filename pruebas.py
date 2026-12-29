#!/usr/bin/env python3
"""
PRUEBAS DE PON OTRA BY MUNDI, con un YouTube simulado.

Uso (guarda este archivo como pruebas.py):
    python3 pruebas.py pon-otra-v13.html          muestra solo lo que falla y el total
    python3 pruebas.py pon-otra-v13.html -v       muestra todo
    python3 pruebas.py pon-otra-v13.html 3 7      corre solo esas partes

Junto al HTML deben estar manifest.webmanifest, la carpeta icons y netlify.toml.
Necesita Python con playwright y un Chrome o Chromium. No usa internet.
Si la parte 15, la 18 o la 19 se detiene, dile cuál Chrome usar: CHROME=/ruta/al/chrome python3 pruebas.py ...
OJO: aquí YouTube y su buscador son imitaciones. Pasar estas pruebas no demuestra
que un video real suene ni que la búsqueda real responda igual.
"""
import base64, io, json, math, os, re, shutil, struct, subprocess, sys, tempfile, unicodedata, urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright

# ---------------------------------------------------------------- YouTube simulado
YT = r"""
(() => {
  const cfg = window.__cfg = Object.assign({latencia: 400, malos: [], dur: 200, bloquear: -1, mudo: -1, sinRed: false, tardos: [], codigo: 150}, window.__cfg || {});
  const R = window.__yt = {j: [], ev: [], vol: [], visto: [], pedidos: []}, ahora = () => Math.round(performance.now());
  let mudos = 0, salto = 0; const real = performance.now.bind(performance); performance.now = () => real() + salto;      // salto: adelanta el reloj para no esperar de verdad los 12 s
  class Player {
    constructor(id, o) {
      const el = document.getElementById(id), d = document.createElement('div');
      d.id = id; d.style.cssText = 'position:absolute;inset:0;background:#223'; el.replaceWith(d);
      this.d = d; this.e = o.events || {}; this.v = 100; this.m = false; this.s = -1; this.base = 0; this.vid = o.videoId; this.oyo = false; this.fs = o.playerVars?.fs; this.n = R.j.push(this) - 1;
      setTimeout(() => this.e.onReady?.({target: this}), 250);
      setInterval(() => { if (this.s === 1 && this.getCurrentTime() >= cfg.dur) { this.base = cfg.dur; this.pon(0); } }, 100);
    }
    pon(s) { this.s = s; if (s === 1) { this.t0 = performance.now(); this.oyo = true; } R.ev.push([ahora(), this.n, s, this.vid]); this.e.onStateChange?.({data: s, target: this}); }
    playVideo() {
      clearTimeout(this.k);
      const b = this.d.getBoundingClientRect(), z = document.querySelector('#pista').getBoundingClientRect();
      R.visto.push(Math.round(100 * Math.max(0, Math.min(b.bottom, z.bottom) - Math.max(b.top, z.top)) / b.height));
      if (cfg.mudo === this.n && !mudos++) return;                                  // video que nunca responde
      R.pedidos.push(this.vid);
      if (cfg.sinRed || cfg.tardos.includes(this.vid)) { this.k = setTimeout(() => { salto += 12500; if (cfg.despierta) this.k = setTimeout(() => this.pon(1), cfg.despierta); }, 150); return; }      // no carga; con despierta, revive después de que la app se cansó
      if (cfg.todosMalos || cfg.malos.includes(this.vid)) { this.k = setTimeout(() => this.e.onError?.({data: cfg.codigo}), 200); return; }
      if (cfg.bloquear === this.n || cfg.bloquear === 'todos') { this.k = setTimeout(() => this.e.onAutoplayBlocked?.({}), 120); return; }
      this.pon(3); this.k = setTimeout(() => this.pon(1), cfg.latencia);
    }
    pauseVideo() { clearTimeout(this.k); if (this.s === 1) this.base = this.getCurrentTime(); if (this.s === 1 || this.s === 3) this.k = setTimeout(() => this.pon(2), 30); }
    stopVideo() { clearTimeout(this.k); this.base = 0; this.pon(5); }
    cueVideoById(x) { clearTimeout(this.k); this.vid = x.videoId || x; this.base = 0; this.oyo = false; this.s = -1; this.k = setTimeout(() => this.pon(5), 100); }
    getCurrentTime() { return this.s === 1 ? this.base + (performance.now() - this.t0) / 1000 : this.base; }
    getDuration() { return this.oyo ? cfg.dur : 0; }
    getVideoData() { return {video_id: this.vid, title: 'Rubén Blades - Patria (Video Oficial)', author: 'Rubén Blades'}; }
    setVolume(v) { this.v = v; R.vol.push([ahora(), this.n, v]); }
    getVolume() { return this.v; } mute() { this.m = true; } unMute() { this.m = false; } isMuted() { return this.m; }
  }
  window.YT = {Player}; setTimeout(() => window.onYouTubeIframeAPIReady?.(), 40);
})();
"""

# ---------------------------------------------------------------- Buscador simulado
# (título, canal, duración, vistas) como los devuelve YouTube, con todo y basura
SALSA = [('20 Grandes Éxitos de Gilberto Santa Rosa - Sus Mejores Exitos', 'Poca Bandas', 'PT1H32M10S', 24e5), ('Tú me recordarás - Salsa Clásica (con letras - lyrics)', 'vikingomusic', 'PT3M19S', 48e6), ("Oscar D'León - Llorarás (Visualizer)", 'OscarDLeonVEVO', 'PT3M42S', 1e7), ("Oscar D'Leon - LLoraras - Salsa (Music Video HD) Audio Original | Dj Intro", 'DJ EDUARDO', 'PT3M51S', 129e6), ('Lebrón Brothers - Salsa y Control (Audio Oficial)', 'LeBrón Brothers', 'PT3M48S', 15e5), ('Grupo Niche - Algo Que Se Quede (Video Oficial)', 'Grupo Niche', 'PT3M52S', 336e6), ('SALSA ROMÁNTICA MIX 2026', 'DJ X', 'PT58M1S', 9e5), ('Carlos Brito - Tú Loco Loco y Yo Tranquilo (Live)', 'CarlosBritoVEVO', 'PT3M22S', 25e6), ("Adolescent's Orquesta - Recuerdos (Letra Oficial)", "Adolescent's Orquesta", 'PT3M59S', 71e6), ('Vivir Mi Vida KARAOKE - Marc Anthony', 'Karaoke Latino', 'PT4M10S', 5e6), ('Lluvia', 'Eddie Santiago - Topic', 'PT4M57S', 11e7), ('La Cura', 'Frankie Ruíz - Topic', 'PT5M2S', 8e7), ('Tú Con Él', 'Frankie Ruíz - Topic', 'PT4M45S', 9e7), ('Cali Pachanguero, Grupo Niche - Video Oficial', 'Codiscos', 'PT4M53S', 129e6), ('Grupo Niche - Cali Pachanguero 40 Años (Video Oficial)', 'Grupo Niche', 'PT5M1S', 9e6), ('En vivo ahora: radio salsa', 'Radio', 'P0D', 1e3), ('Marc Anthony - Vivir Mi Vida (Official Video)', 'marcanthonyVEVO', 'PT4M12S', 15e8)]
PEDRO = [('Ruben Blades Pedro Navaja Video Original', 'MrJulio1959', 'PT7M24S', 4e7), ('Pedro Navaja', 'Willie Colón & Rubén Blades - Topic', 'PT7M23S', 19e7), ('Rubén Blades - Pedro Navaja (Letra)', 'Letras Salsa', 'PT7M20S', 3e6), ('PEDRO NAVAJA - RUBEN BLADES EN VIVO', 'Conciertos', 'PT9M1S', 9e5), ('Rubén Blades - Pedro Navaja [Audio Oficial]', 'Fania Records', 'PT7M22S', 5e6), ('Orquesta Platería - Pedro Navaja', 'Orquesta Platería', 'PT7M10S', 2e6), ('Plástico', 'Willie Colón & Rubén Blades - Topic', 'PT6M37S', 9e6)]
BLADES = [('Pedro Navaja', 'Willie Colón & Rubén Blades - Topic', 'PT7M23S', 19e7), ('Plástico', 'Willie Colón & Rubén Blades - Topic', 'PT6M37S', 9e6), ('Rubén Blades - Patria', 'Rubén Blades', 'PT4M15S', 7e6), ('Rubén Blades - Amor y Control (Official Audio)', 'RubenBladesVEVO', 'PT4M51S', 9e6), ('Rubén Blades - Decisiones', 'Rubén Blades', 'PT5M5S', 8e6), ('Buscando Guayaba', 'Willie Colón & Rubén Blades - Topic', 'PT5M43S', 6e6), ('Rubén Blades - Ligia Elena', 'Fania Records', 'PT5M50S', 4e6), ('Rubén Blades - Maestra Vida (Remastered 2025)', 'Fania Records', 'PT5M10S', 3e6), ('Rubén Blades - El Cantante', 'Rubén Blades', 'PT5M40S', 2e6), ('Rubén Blades - Todos Vuelven', 'Rubén Blades', 'PT5M12S', 2e6), ('Rubén Blades - Sin Tu Cariño', 'Fania Records', 'PT5M0S', 2e6)]
BASE = {}
def meter(pre, lista):
    ids = [f'{pre}{i:08d}' for i in range(len(lista))]; BASE.update(zip(ids, lista)); return ids
MALUMA = [('Maluma - Borró Cassette (Official Video)', 'MalumaVEVO', 'PT3M37S', 9e8), ('Borró Cassette', 'Maluma - Topic', 'PT3M27S', 6e7), ('Maluma - Borró Cassette (Letra)', 'Letras', 'PT3M28S', 3e6), ('Maluma - Borró Cassette (Audio)', 'MalumaVEVO', 'PT3M27S', 9e6), ('Maluma - El Perdedor (Official Video)', 'MalumaVEVO', 'PT3M29S', 8e8)]
# Un artista con más de ocho canciones: la versión en vivo y el remix quedan al final por relevancia
FONSI = [(f'Luis Fonsi - {t} (Official Video)', 'LuisFonsiVEVO', 'PT3M40S', 9e8) for t in ('Despacito', 'Imposible', 'Calypso', 'Sola', 'Girasoles', 'Vacío', 'Perfecta', 'Corazón', 'Gritar', 'Llueve', 'Tentación')] + [('Luis Fonsi - Despacito (En Vivo)', 'Conciertos', 'PT4M2S', 1e4), ('Luis Fonsi - Despacito (Remix)', 'LuisFonsiVEVO', 'PT3M50S', 1e5)]
# Una canción con ocho copias del mismo video, y después un remix y otra canción
AMOR = [(f'Los Prueba - Amor Eterno (Letra {i})', f'Letras {i}', 'PT3M10S', 5e6) for i in range(9)] + [('Los Prueba - Amor Eterno (Remix)', 'DJ Z', 'PT3M30S', 1e3), ('Los Prueba - Amor Eterno en vivo', 'Conciertos', 'PT4M0S', 1e3)]
LISTAS = {'luis fonsi': meter('fon', FONSI), 'amor eterno': meter('amo', AMOR), 'salsa romantica': meter('sal', SALSA), 'pedro navaja': meter('ped', PEDRO), 'ruben blades': meter('bla', BLADES), 'maluma borro casete': meter('mal', MALUMA)}
SIN_PERMISO, FUERA_DE_PANAMA = LISTAS['ruben blades'][9], LISTAS['ruben blades'][10]
sin_tildes = lambda t: unicodedata.normalize('NFD', t).encode('ascii', 'ignore').decode().lower()
class Buscador:
    def __init__(s): s.falla = None; s.pedidos = []
    def __call__(s, ruta, q):
        s.pedidos.append(ruta)
        if s.falla: return s.falla
        if q.get('key') == 'mala': return 400, {'error': {'code': 400, 'message': 'API key not valid.', 'details': [{'reason': 'API_KEY_INVALID'}]}}
        if ruta == 'search': return 200, {'items': [{'id': {'videoId': i}} for i in LISTAS.get(sin_tildes(q['q'].split(' -')[0]), [])]}
        if ruta == 'playlistItems': return 200, {'items': [{'contentDetails': {'videoId': i}} for i in LISTAS['ruben blades'][:5]]}
        r = []
        for i in q['id'].split(','):
            if i in BASE:
                t, c, d, v = BASE[i]; cd = {'duration': d}
                if i == FUERA_DE_PANAMA: cd['regionRestriction'] = {'blocked': ['PA']}
                r.append({'id': i, 'snippet': {'title': t, 'channelTitle': c}, 'contentDetails': cd, 'statistics': {'viewCount': str(int(v))}, 'status': {'embeddable': i != SIN_PERMISO}})
            else: r.append({'id': i})
        return 200, {'items': r}

# ---------------------------------------------------------------- Herramientas
GANCHO = 'window.__p={partir,entender,parecidas,sinRepetir,fx,RITMOS,ARRANQUE,GENEROS,norm,estilo:()=>estilo,fila:()=>fila};'
def abrir_navegador(p):
    a = ['--autoplay-policy=user-gesture-required', '--no-sandbox']
    for ruta in (os.environ.get('CHROME'), None, '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser'):
        try: return p.chromium.launch(args=a, **({'executable_path': ruta} if ruta else {}))
        except Exception as e: ult = e
    raise ult
CARPETA = Path('.')      # donde está el HTML que se prueba, con el manifest y los íconos al lado
TIPOS = {'.webmanifest': 'application/manifest+json', '.png': 'image/png'}
class Caso:
    def __init__(s, nav, html, w=1280, h=720, cel=False, cfg=None, api=None, ajustes=None, sin_grande=False):
        s.c = nav.new_context(viewport={'width': w, 'height': h}, has_touch=cel, is_mobile=cel, locale='es-PA', timezone_id='America/Panama'); s.g = s.c.new_page(); s.err = []
        s.g.on('pageerror', lambda e: s.err.append(str(e)))
        if sin_grande: s.g.add_init_script("Object.defineProperty(Document.prototype,'fullscreenEnabled',{get:()=>false})")
        if cfg: s.g.add_init_script('window.__cfg=' + json.dumps(cfg))
        if ajustes: s.g.add_init_script(f"localStorage.getItem('ponotra.ajustes')||localStorage.setItem('ponotra.ajustes',{json.dumps(json.dumps(ajustes))})")
        def ruta(r):
            u = r.request.url; q = urllib.parse.urlparse(u)
            if u.startswith('https://ponotra.test/'):
                if q.path == '/': return r.fulfill(body=html, content_type='text/html; charset=utf-8')
                f = CARPETA / q.path[1:]
                return r.fulfill(body=f.read_bytes(), content_type=TIPOS[f.suffix]) if f.suffix in TIPOS and f.is_file() else r.fulfill(status=404, body='')
            if 'youtube.com/iframe_api' in u: return r.fulfill(body=YT, content_type='text/javascript')
            if 'googleapis.com/youtube' in u and api:
                st, j = api(q.path.split('/')[-1], dict(urllib.parse.parse_qsl(q.query))); return r.fulfill(status=st, body=json.dumps(j), content_type='application/json', headers={'access-control-allow-origin': '*'})
            return r.abort()
        s.c.route('**/*', ruta); s.g.goto('https://ponotra.test/'); s.g.wait_for_timeout(200)
    def js(s, x, *a): return s.g.evaluate(x, *a)
    def esperar(s, ms): s.g.wait_for_timeout(ms)
    def modo(s): return s.js('document.body.dataset.modo')
    def hasta(s, m, ms=45000): s.g.wait_for_function('m=>document.body.dataset.modo===m', arg=m, timeout=ms)
    def dice(s): return s.g.inner_text('#dj')
    def pedir(s, t, ms=350): s.g.fill('#texto', t); s.g.press('#texto', 'Enter'); s.esperar(ms)
    def opciones(s): return s.js('[...document.querySelectorAll("#opLista button")].map(b=>[b.querySelector("strong").textContent,b.querySelector(".canal").textContent,b.querySelector(".dato").firstChild.textContent,b.querySelector("b").textContent])')
    def tocar(s, n, ms=350): s.g.click(f'#opLista li:nth-child({n}) button'); s.esperar(ms)
    def varias(s, ms=350): s.g.click('#opVarias'); s.esperar(ms)
    def ritmo(s, n): s.g.click(f'#pared button:has-text("{n}")'); s.hasta('sonando'); s.esperar(600)
    def plato(s, n): return s.js('n=>{const c=document.querySelector("#plato"+n);return {rol:c.querySelector(".rol").textContent,tema:c.querySelector(".tema").textContent,artista:c.querySelector(".artista").textContent}}', n)
    def fila(s): return s.js('[...document.querySelectorAll("#fila strong")].map(x=>x.textContent)')
    def eventos(s): return s.js('__yt.ev')
    def cerrar(s, ver): ver('sin errores de código', not s.err, s.err[:2]); s.c.close()
def tramos(ev):
    ab, r = {}, []
    for t, n, e, v in ev:
        if e == 1 and n not in ab: ab[n] = (t, v)
        elif e in (0, 2, 5) and n in ab: r.append((n, ab[n][1], ab[n][0], t)); del ab[n]
    fin = max([x[0] for x in ev] + [0]); return sorted(r + [(n, v, a, fin) for n, (a, v) in ab.items()], key=lambda x: x[2])
def encimados(tr): return sum(max(0, min(a[3], b[3]) - max(a[2], b[2])) for i, a in enumerate(tr) for b in tr[i + 1:] if a[0] != b[0])
MERENGUES = {'Suavemente', 'Tu Sonrisa', 'Nuestra Canción', 'La Bilirrubina', 'La Dueña del Swing', 'Tiburón', 'Guallando', 'Niña Bonita', 'Si Antes Te Hubiera Conocido'}

# ---------------------------------------------------------------- Las pruebas
def p1(C, ver):
    "Cambio automático"
    c = C(cfg={'dur': 16, 'latencia': 600}); c.ritmo('Reguetón'); s = c.plato(2)['tema']; c.hasta('cambiando'); c.hasta('sonando'); c.esperar(400); tr = tramos(c.eventos())
    ver('nunca suenan dos videos a la vez cuando cambia solo', encimados(tr) == 0, f'{encimados(tr)} ms'); ver('entra el que estaba anunciado', c.plato(2)['tema'] == s and c.plato(2)['rol'] == 'Suena', c.plato(2))
    ver('entre pausa y arranque pasa poco', tr[1][2] - tr[0][3] < 1200, f'{tr[1][2] - tr[0][3]} ms'); ver('el otro plato ya tiene la próxima', c.plato(1)['rol'] == 'Sigue' and c.plato(1)['tema'] != s, c.plato(1))
    c.hasta('cambiando'); c.hasta('sonando'); c.hasta('cambiando'); c.hasta('sonando'); tr = tramos(c.eventos()); ver('tres cambios seguidos sin encimar', encimados(tr) == 0 and len(tr) >= 4, len(tr)); c.cerrar(ver)
    c = C(cfg={'dur': 200, 'latencia': 200}, ajustes={'largo': 60}); c.ritmo('Salsa'); c.js('__yt.j[0].base=57'); c.hasta('cambiando', 8000); ver('respeta el largo elegido en Ajustes', True); c.cerrar(ver)
def p2(C, ver):
    "Pedidos mientras suena (sin clave)"
    c = C(); c.ritmo('Salsa'); a = c.plato(1)['tema']; n = len([e for e in c.eventos() if e[1] == 0]); c.pedir('ponme un poco de merengue por favor')
    ver('la que suena no se toca', c.plato(1)['tema'] == a and c.modo() == 'sonando' and len([e for e in c.eventos() if e[1] == 0]) == n); ver('la próxima ya es del ritmo pedido', c.plato(2)['tema'] in MERENGUES, c.plato(2)); ver('la fila también', set(c.fila()) <= MERENGUES and len(c.fila()) >= 5, c.fila())
    c.pedir('Despacito'); ver('una canción puntual se pone de próxima', c.plato(2)['tema'] == 'Despacito', c.dice()); c.pedir('Bailando'); ver('la segunda espera su turno', c.fila()[0] == 'Bailando', c.fila()); c.pedir('Shakira'); ver('cambiar de música respeta las pedidas', 'Bailando' in c.fila() and c.plato(2)['tema'] == 'Despacito', c.fila())
    c.pedir('heavy metal finlandés'); ver('si no la tiene, explica qué hacer', 'Conecta la búsqueda' in c.dice(), c.dice()); c.pedir('bájale'); ver('volumen por texto', 'Volumen en 85' in c.dice(), c.dice()); ver('y la música siguió', c.modo() == 'sonando' and c.plato(1)['tema'] == a); c.cerrar(ver)
    c = C(); c.pedir('Queen'); c.hasta('sonando'); c.esperar(500); ver('un artista con una sola canción arranca y después sigue algo parecido', c.plato(1)['tema'] == 'Another One Bites the Dust' and len(c.fila()) >= 5, c.fila()); c.pedir('Michael Jackson'); ver('dos canciones de un artista entran juntas', {'Billie Jean', 'Beat It'} <= set([c.plato(2)['tema']] + c.fila()), c.fila())
    c.pedir('https://youtu.be/abcdefghijk', 500); ver('un enlace entra con su título', 'Patria' in [c.plato(2)['tema']] + c.fila() or 'Video de YouTube' in c.fila(), [c.plato(2)['tema']] + c.fila()); c.cerrar(ver)
def p3(C, ver):
    "Mezcla a mano"
    c = C(ajustes={'mezcla': 4}); c.ritmo('Pop latino'); c.g.click('#mezclar'); c.hasta('mezclando'); c.hasta('sonando'); c.esperar(250); tr = tramos(c.eventos()); e = encimados(tr); ver('las dos suenan encimadas durante la mezcla', 3600 < e < 4800, f'{e} ms')
    u, pot = {0: 100, 1: 0}, []
    for t, n, x in c.js('__yt.vol'):
        u[n] = x
        if tr[1][2] <= t <= tr[1][2] + 4000: pot.append((u[0] / 100) ** 2 + (u[1] / 100) ** 2)
    ver('el volumen total no se hunde a mitad', min(pot) > .92 and max(pot) < 1.08, f'{min(pot):.2f} a {max(pot):.2f}'); ver('queda la nueva a tope', u[1] == 100 and c.plato(2)['rol'] == 'Suena'); c.cerrar(ver)
    c = C(cfg={'latencia': 500}); c.ritmo('Bachata'); b = c.g.locator('#fader').bounding_box(); y = b['y'] + b['height'] / 2; X = lambda k: b['x'] + 16 + (b['width'] - 32) * k; m = c.g.mouse
    m.move(X(0), y); m.down(); m.move(X(.5), y, steps=6); c.esperar(200); ver('no baja la que suena mientras la otra carga', c.js('__yt.j[0].v') >= 98); c.esperar(1300); v = c.js('__yt.j.map(j=>[j.s,j.v])'); ver('a la mitad suenan parejas', v[0][0] == v[1][0] == 1 and abs(v[0][1] - 71) < 4 and abs(v[1][1] - 71) < 4, v)
    m.move(X(1), y, steps=5); m.up(); c.esperar(700); ver('al llegar al otro lado termina', c.modo() == 'sonando' and c.plato(2)['rol'] == 'Suena', c.modo()); m.move(X(1), y); m.down(); m.move(X(.7), y, steps=4); c.esperar(1300); m.move(X(1), y, steps=4); m.up(); c.esperar(500); ver('si te arrepientes, sigue la misma', c.modo() == 'sonando' and c.plato(2)['rol'] == 'Suena', c.modo())
    c.js('__yt.j[0].playVideo()'); c.hasta('mezclando'); ver('dar play dentro del otro video también mezcla', True); c.cerrar(ver)
def p4(C, ver):
    "Cuando YouTube falla o se demora"
    malos = ['DiItGE3eAyQ', '7zp1TbLFPp8', 'hXI8RQYC36Q', '_I_D_8Z4sJE', 'wnJ6LuUFpMo', 'TmKh7lAwnBI']; c = C(cfg={'dur': 16, 'malos': malos}); c.g.click('#pared button:has-text("Reguetón")'); c.hasta('sonando'); ver('salta los videos que no se dejan', c.plato(1)['tema'] in {'Tití Me Preguntó', 'Provenza', 'Tusa', 'Quédate (Sesión 52)'}, c.plato(1)); c.hasta('cambiando'); c.hasta('sonando'); ver('también al cambiar solo, sin encimar', encimados(tramos(c.eventos())) == 0); c.cerrar(ver)
    c = C(cfg={'dur': 16, 'bloquear': 1}); c.ritmo('Salsa'); s = c.plato(2)['tema']; c.hasta('cambiando'); c.hasta('sonando'); ver('si el navegador bloquea un plato, sigue en el otro', c.plato(1)['tema'] == s and c.plato(1)['rol'] == 'Suena', c.plato(1)); c.cerrar(ver)
    c = C(cfg={'dur': 16}); c.ritmo('Salsa'); s = c.plato(2)['tema']; c.js('__cfg.latencia=7000'); c.hasta('cambiando'); c.hasta('sonando'); ver('un anuncio de 7 s antes del tema: espera y entra el mismo', c.plato(2)['tema'] == s, c.plato(2)); c.cerrar(ver)
    c = C(cfg={'dur': 16, 'mudo': 1}); c.ritmo('Salsa'); c.hasta('cambiando'); c.hasta('sonando'); ver('un video que nunca responde: sigue con otro', c.plato(2)['rol'] == 'Suena'); c.cerrar(ver)
def p5(C, ver):
    "Pausa, fila y sesión"
    c = C(); c.ritmo('Cumbia'); c.g.click('#pausa'); c.hasta('pausado'); c.esperar(450); ver('pausa', c.js('__yt.j[0].s') == 2); c.g.click('#pausa'); c.hasta('sonando'); c.esperar(200); ver('sigue a volumen completo', c.js('__yt.j[0].v') == 100)
    f = c.fila(); c.g.click('#fila li:nth-child(3) .acc button:first-child'); c.esperar(250); ver('adelantar una de la fila', c.plato(2)['tema'] == f[2], c.plato(2)); f = c.fila(); c.g.click('#fila li:nth-child(1) .acc button:last-child'); c.esperar(150); ver('quitar una de la fila', f[0] not in c.fila()); s = c.plato(2)['tema']; c.g.click('#plato2 .tiempo button'); c.esperar(250); ver('cambiar la que espera', c.plato(2)['tema'] != s)
    for x in 'corneta scratch sirena redoble'.split(): c.g.click(f'[data-efecto={x}]')
    c.esperar(2700); ver('los efectos bajan la música y la devuelven', c.js('__yt.j[0].v') == 100); t = c.plato(1)['tema']; c.g.reload(); c.esperar(300); ver('al recargar ofrece seguir donde quedó', t in c.g.inner_text('#retomar')); c.g.click('#retomar'); c.hasta('sonando'); ver('y retoma el mismo tema', c.plato(1)['tema'] == t); c.cerrar(ver)
    c = C(cfg={'dur': 14}); c.pedir('Queen'); c.hasta('sonando'); c.pedir('vacía la fila'); ver('vaciar la fila no toca la que suena', c.modo() == 'sonando' and not c.fila()); c.js("window.__m=[];new MutationObserver(()=>__m.push(document.body.dataset.modo)).observe(document.body,{attributes:true,attributeFilter:['data-modo']})"); c.hasta('terminado'); ver('al final espera, sin parpadeos', c.js('__m') == ['terminado'], c.js('__m')); c.pedir('cumbia'); c.hasta('sonando'); ver('un pedido nuevo la vuelve a arrancar', c.plato(1)['tema'] != 'Another One Bites the Dust'); c.cerrar(ver)
def p6(C, ver):
    "Entender pedidos y limpiar títulos"
    c = C(); P = lambda t, k: c.js('([t,k])=>{const r=__p.partir(t,k);return r.a+" | "+r.t}', [t, k]); E = lambda t: c.js('t=>{const r=__p.entender(t);return r.que+(r.texto?":"+r.texto:"")+(r.id?":"+r.id:"")}', t)
    for t, k, e in [('Luis Fonsi - Despacito ft. Daddy Yankee', 'LuisFonsiVEVO', 'Luis Fonsi | Despacito ft. Daddy Yankee'), ('21. El Perdón - Nicky Jam y Enrique Iglesias (Official Music Video YTMAs)', 'NickyJamTV', 'Nicky Jam y Enrique Iglesias | El Perdón'), ('X (EQUIS) - Nicky Jam x J. Balvin | Video Oficial (Prod. Afro Bros & Jeon)', 'NickyJamTV', 'Nicky Jam x J. Balvin | X (Equis)'), ('BAD BUNNY x JHAY CORTEZ - DÁKITI (Video Oficial)', 'Bad Bunny', 'Bad Bunny x Jhay Cortez | Dákiti'), ('"ASÍ SOY YO" - VIDEO OFICIAL - SAMY Y SANDRA SANDOVAL', 'Samy y Sandra Sandoval', 'Samy y Sandra Sandoval | Así Soy Yo'), ('Elvis Crespo - Nuestra Cancion (Cover Audio)', 'ElvisCrespoVEVO', 'Elvis Crespo | Nuestra Cancion'), ('a-ha - Take On Me (Official Video) [4K]', 'a-ha', 'a-ha | Take On Me'), ('La Bilirrubina', 'Juan Luis Guerra 4.40 - Topic', 'Juan Luis Guerra 4.40 | La Bilirrubina'), ('Guns N&#39; Roses - Sweet Child O&#39; Mine (Official Music Video)', 'GunsNRosesVEVO', "Guns N' Roses | Sweet Child O' Mine")]: ver('título: ' + t[:45], P(t, k) == e, P(t, k))
    for t, e in [('ponme salsa vieja por favor', 'musica:salsa vieja'), ('DJ, quiero escuchar un poco de Rubén Blades', 'musica:Rubén Blades'), ('¡Pon otra!', 'mezclar'), ('la siguiente', 'mezclar'), ('cámbiala ya', 'mezclar'), ('música para cenar', 'musica:música para cenar'), ('Suéltame un reguetón', 'musica:reguetón'), ('https://youtu.be/YXnjy5YlDwk?si=abc', 'enlace:YXnjy5YlDwk'), ('https://www.youtube.com/playlist?list=PLabcdefghijklmnop', 'lista:PLabcdefghijklmnop'), ('pausa', 'pausar'), ('La Bilirrubina', 'musica:La Bilirrubina'), ('la bachata', 'musica:la bachata'), ('vacía la fila', 'vaciar')]: ver('pedido: ' + t[:45], E(t) == e, E(t))
    ids = c.js('__p.ARRANQUE.map(t=>t.id)'); ver('la música de arranque no tiene repetidas ni ids mal copiados', len(ids) == len(set(ids)) and all(re.fullmatch(r'[\w-]{11}', i) for i in ids), len(ids)); ver('cada ritmo tiene música', c.js('__p.GENEROS.every(g=>__p.ARRANQUE.filter(t=>t.g.includes(g.k)).length>=6)')); c.cerrar(ver)
def p7(C, ver):
    "Búsqueda con clave"
    api = Buscador(); c = C(api=api); est = lambda: c.g.inner_text('#estadoClave'); c.g.fill('#clave', 'mala'); c.g.click('#formClave .fuerte'); c.esperar(250); ver('clave mala: lo dice y no la guarda', 'no es válida' in est() and not c.js("JSON.parse(localStorage.getItem('ponotra.ajustes')||'{}').clave"), est()); c.g.fill('#clave', 'buena-1234'); c.g.click('#formClave .fuerte'); c.esperar(250); ver('clave buena: conecta', 'Conectada' in est(), est())
    c.pedir('ponme salsa romántica'); c.varias(); c.hasta('sonando'); c.esperar(400); st = c.js('__p.estilo().todos.map(t=>t.a+" | "+t.t)'); todo = sin_tildes(' '.join(st)); ver('deja fuera mixes largos, karaokes y transmisiones', not re.search('grandes exitos|mix|karaoke|radio', todo), st); ver('sin canciones repetidas', todo.count('pachanguero') == 1 and todo.count('lloraras') == 1, st); ver('quedan suficientes', len(st) >= 9, len(st)); ver('gasta una sola búsqueda', api.pedidos.count('search') == 1, api.pedidos.count('search'))
    c.pedir('Pedro Navaja'); c.tocar(1); ver('una canción: entra solo la versión que tocas', c.plato(2)['tema'] == 'Pedro Navaja' and 'Pedro Navaja' not in c.fila(), c.plato(2)); ver('la música que iba sigue después', len(c.fila()) >= 6)
    c.pedir('Rubén Blades'); c.varias(); st = c.js('__p.estilo().todos.map(t=>t.t)'); ver('un artista: varias canciones', len(st) == 9, st); ver('respeta país y permiso', 'Todos Vuelven' not in st and 'Sin Tu Cariño' not in st); k = len(api.pedidos); c.pedir('ruben blades'); c.varias(); ver('repetir un pedido no gasta otra búsqueda', len(api.pedidos) == k)
    c.pedir('https://www.youtube.com/playlist?list=PLabcdefghijklmnop'); ver('abre una lista', c.js('__p.estilo().nombre') == 'tu lista', c.dice()); c.pedir('zzz qqq'); ver('sin resultados: lo explica', 'no me dio canciones' in c.dice(), c.dice())
    api.falla = (403, {'error': {'code': 403, 'errors': [{'reason': 'quotaExceeded'}]}}); c.pedir('shakira'); ver('cuota agotada: avisa y usa la música de arranque', 'Se acabaron las búsquedas' in c.dice(), c.dice()); api.falla = (403, {'error': {'code': 403, 'details': [{'reason': 'API_KEY_HTTP_REFERRER_BLOCKED'}]}}); c.pedir('otra cosa rara'); ver('clave de otro sitio: dice cuál agregar', 'https://ponotra.test/*' in c.dice(), c.dice()); ver('la música nunca paró', c.modo() == 'sonando' and not [e for e in c.eventos() if e[1] == 0 and e[2] == 2]); c.cerrar(ver)
def p8(C, ver):
    "Pantallas y reglas de YouTube"
    M = """()=>{const P=document.querySelector('#pista'),z=P.getBoundingClientRect();return {v:[...document.querySelectorAll('.video')].map(v=>{const b=v.getBoundingClientRect();let t=0;for(let i=1;i<10;i++)for(let j=1;j<10;j++){const x=b.left+b.width*i/10,y=b.top+b.height*j/10;if(y<z.top+1||y>z.bottom-1)continue;const e=document.elementFromPoint(x,y);if(!e||!v.contains(e))t++}return [b.width,b.height,t]}),d:document.documentElement.scrollWidth-innerWidth+P.scrollWidth-P.clientWidth,s:document.fonts.size}}"""
    for n, w, h, cel in [('celular chico', 360, 640, 1), ('celular', 390, 760, 1), ('celular grande', 412, 840, 1), ('celular acostado', 844, 390, 1), ('tableta', 800, 1180, 1), ('laptop', 1280, 620, 0), ('monitor', 1440, 800, 0), ('tele', 1920, 1080, 0)]:
        c = C(w=w, h=h, cel=bool(cel)); d0 = c.js(M)['d']; c.ritmo('Navidad'); r = c.js(M); ver(n + ': videos de 200 px o más', all(a >= 200 and b >= 200 for a, b, _ in r['v']), r['v']); ver(n + ': nada tapa los videos', all(t == 0 for *_, t in r['v']), r['v']); ver(n + ': nada se sale de la pantalla', d0 <= 0 and r['d'] <= 0, (d0, r['d']))
        c.js("document.querySelector('.firma').scrollIntoView({behavior:'instant',block:'center'})"); c.esperar(150)
        f = c.js("()=>{const i=document.querySelector('.firma'),b=i.getBoundingClientRect(),z=document.querySelector('#pista').getBoundingClientRect();return {carga:i.complete&&i.naturalWidth===373,ancho:b.width,razon:b.width/b.height,cabe:b.left>=0&&b.right<=innerWidth&&b.top>=z.top&&b.bottom<=z.bottom}}")
        ver(n + ': el logo carga, se ve completo y sin deformarse', f['carga'] and f['ancho'] >= 200 and abs(f['razon'] - 373 / 134) < .05 and f['cabe'], f); c.cerrar(ver)
    c = C(w=390, h=760, cel=True, cfg={'dur': 16}); c.ritmo('Salsa')
    for _ in range(2): c.esperar(500); c.js("document.querySelector('#ajustes').scrollIntoView({behavior:'instant'})"); c.hasta('cambiando'); c.hasta('sonando')
    ver('el video que arranca solo queda a la vista, aunque estés más abajo', min(c.js('__yt.visto')) >= 60, c.js('__yt.visto')); c.cerrar(ver)
def p9(C, ver):
    "Sonido de los efectos"
    J = """async([q,s])=>{const {fx,RITMOS}=__p,g={ctx:fx.ctx,sal:fx.sal,ruido:fx.ruido,eco:fx.eco},c=new OfflineAudioContext(1,44100*s,44100);fx.montar(c);
      if(RITMOS[q]){const r=RITMOS[q],d=60/r.bpm/4;fx.subida(.04,2.3);let k=0;for(let t=.89;k<24;t+=d,k++)for(const i in r.p)if(r.p[i].includes(k%16))fx.golpe(i,t,Math.min(1,.45+k/14)*.8);fx.remate(.89+d*24,.75)}else if(q==='rebobinar')fx.rebobinar(.05);else fx[q](.05);
      const a=(await c.startRendering()).getChannelData(0);Object.assign(fx,g);let p=0,e=0;for(const x of a){p=Math.max(p,Math.abs(x));e+=x*x}return [p,Math.sqrt(e/a.length)]}"""
    c = C(); c.ritmo('Salsa'); r = {q: c.js(J, [q, s]) for q, s in [('corneta', 2), ('scratch', 1), ('sirena', 3), ('redoble', 2), ('rebobinar', 2)] + [(k, 5) for k in c.js('Object.keys(__p.RITMOS)')]}; ver('ningún efecto satura', all(p < 1 for p, _ in r.values()), {k: round(v[0], 2) for k, v in r.items()}); ver('todos se oyen', all(e > .01 for _, e in r.values()), {k: round(v[1], 3) for k, v in r.items()}); c.cerrar(ver)
    for m in ('percusion', 'rebobinado', 'suave'):
        c = C(cfg={'dur': 16, 'latencia': 600}, ajustes={'cambio': m}); c.ritmo('Salsa'); c.js("()=>{const {fx}=__p,a=fx.ctx.createAnalyser();a.fftSize=2048;fx.sal.connect(a);const d=new Float32Array(2048);window.__n=[];setInterval(()=>{a.getFloatTimeDomainData(d);let s=0;for(const x of d)s+=x*x;__n.push([performance.now(),Math.sqrt(s/2048),__yt.j.some(j=>j.s===1&&j.v>=8)])},40)}"); c.hasta('cambiando'); c.hasta('sonando'); c.esperar(200)
        peor, ini = 0, None
        for t, e, v in c.js('__n'):
            if v or e > .012: ini = None
            else: ini = ini or t; peor = max(peor, t - ini)
        ver(f'cambio «{m}» sin silencios', peor < 400, f'{peor:.0f} ms'); c.cerrar(ver)

def p10(C, ver):
    "Look Rótulo e ícono"
    for n, w, h, cel in [('celular chico', 360, 640, 1), ('celular', 390, 844, 1), ('tableta', 800, 1180, 1), ('laptop', 1280, 720, 0), ('tele', 1920, 1080, 0)]:
        c = C(w=w, h=h, cel=bool(cel)); r = c.js("""()=>{const z=document.querySelector('#pista').getBoundingClientRect(),q=document.querySelector('.cartel').getBoundingClientRect();return [...document.querySelectorAll('#pared button')].map(b=>{const k=b.getBoundingClientRect(),e=document.elementFromPoint(k.left+k.width/2,k.top+k.height/2);return [b.textContent,k.height,k.top>=q.bottom-1&&k.bottom<=z.bottom+1,e===b]})}""")
        ver(n + ': los 11 ritmos se ven sin bajar y se pueden tocar', len(r) == 11 and all(a >= 44 and v and t for _, a, v, t in r), r); c.cerrar(ver)
    c = C(w=360, h=640, cel=True); c.ritmo('Salsa'); r = c.js("""()=>{const L=s=>{const m=s.match(/[\\d.]+/g).slice(0,3).map(x=>{x/=255;return x<=.03928?x/12.92:((x+.055)/1.055)**2.4});return .2126*m[0]+.7152*m[1]+.0722*m[2]};return ['#mezclar','#pausa'].map(q=>{const e=document.querySelector(q),a=L(getComputedStyle(e).color),b=L(getComputedStyle(e,'::before').backgroundColor);return (Math.max(a,b)+.05)/(Math.min(a,b)+.05)})}"""); ver('los botones de la mesa amarilla se leen bien', min(r) > 4.5, r)
    c.js("document.querySelector('.mesa').scrollIntoView({behavior:'instant',block:'center'})"); c.g.click('#mezclar'); c.hasta('mezclando'); ver('y mezclan', True); c.cerrar(ver)
    c = C(); c.esperar(500); m = c.js("""async()=>{const m=await (await fetch(document.querySelector('link[rel=manifest]').href)).json(),r=[];for(const i of m.icons){const im=new Image();im.src=i.src;await im.decode();const c=document.createElement('canvas');c.width=c.height=im.width;const x=c.getContext('2d',{willReadFrequently:true});x.drawImage(im,0,0);const d=x.getImageData(0,0,c.width,c.height).data;let lejos=0,am=0;const n=c.width;for(let y=0;y<n*.6;y++)for(let q=0;q<n;q++){const p=(y*n+q)*4;if(d[p]>240&&d[p+1]>190&&d[p+2]<40){am++;lejos=Math.max(lejos,Math.hypot(q-n/2,y-n/2)/n)}}r.push([im.width+'x'+im.height===i.sizes,i.purpose,am/n/n,lejos,d[3]])}return {n:m.name,d:m.display,r,apple:new URL(document.querySelector('link[rel=apple-touch-icon]').href).pathname}}""")
    ver('se puede instalar, con ícono de 192 y 512', m['n'] == 'Pon Otra by Mundi' and m['d'] == 'standalone' and m['apple'] == '/icons/icon-192.png' and len(m['r']) == 4 and all(x[0] and x[4] == 255 and x[2] > .05 for x in m['r']), m)
    ver('en Android el recorte en círculo no corta la palabra', all(x[3] <= .4 for x in m['r'] if x[1] == 'maskable'), m); c.cerrar(ver)

def p13(C, ver):
    "By Mundi en la portada"
    for n, w, h, cel in [('celular chico', 360, 640, 1), ('celular', 390, 844, 1), ('celular acostado', 844, 390, 1), ('tableta', 800, 1180, 1), ('laptop', 1280, 720, 0), ('tele', 1920, 1080, 0)]:
        c = C(w=w, h=h, cel=bool(cel)); r = c.js("""()=>{const q=s=>document.querySelector(s).getBoundingClientRect(),m=q('.rotulo small'),o=q('.rotulo span:nth-of-type(2)'),p=q('.cartel p'),z=q('.cartel');return {t:document.querySelector('.rotulo small').textContent,alto:parseFloat(getComputedStyle(document.querySelector('.rotulo small')).fontSize),bajo:m.top+m.height/2>o.top+o.height/2,derecha:m.left+m.width/2>o.left+o.width/2,pisa:!(m.right<=p.left||m.left>=p.right||m.bottom<=p.top+2||m.top>=p.bottom),cabe:m.left>=0&&m.right<=innerWidth&&m.bottom<=z.bottom}}""")
        ver(n + ': «By Mundi» va abajo a la derecha de «Otra», se lee y no pisa nada', r['t'] == 'By Mundi' and r['alto'] >= 16 and r['bajo'] and r['derecha'] and r['cabe'] and not r['pisa'], r)
        ver(n + ': la pestaña dice el nombre completo', c.g.title() == 'Pon Otra by Mundi', c.g.title()); c.ritmo('Salsa')
        r = c.js("""()=>{const q=s=>document.querySelector(s).getBoundingClientRect(),h=q('h1'),s=q('h1 small'),v=q('#cajaVolumen'),e=q('header'),f=getComputedStyle(document.querySelector('h1 small'));return {t:document.querySelector('h1').textContent,letra:parseFloat(f.fontSize),cabe:h.left>=0&&h.right<=v.left&&s.bottom<=e.bottom&&q('.ir').right<=innerWidth}}""")
        ver(n + ': la cabina dice «Pon Otra By Mundi» y cabe', r['t'] == 'Pon Otra By Mundi' and r['letra'] >= 14 and r['cabe'], r); ver(n + ': y la pestaña también, mientras suena', c.g.title().endswith('| Pon Otra by Mundi'), c.g.title())
        ver(n + ': no queda ningún «Pon Otra» sin «By Mundi»', c.js("()=>{const x=document.body.cloneNode(true);x.querySelectorAll('script').forEach(e=>e.remove());return !/pon\\s+otra(?!\\s*by mundi)/i.test(x.textContent)}")); c.cerrar(ver)

def p11(C, ver):
    "Instalación como app"
    archivos = ['manifest.webmanifest', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/maskable-432.png', 'icons/entrada-768.png']
    for a in archivos: ver(a + ' existe', (CARPETA / a).is_file())
    m = json.loads((CARPETA / 'manifest.webmanifest').read_text('utf-8'))
    pide = {'name': 'Pon Otra by Mundi', 'short_name': 'Pon Otra by Mundi', 'lang': 'es', 'id': '/', 'start_url': '/', 'scope': '/', 'display': 'standalone', 'background_color': '#C8102E', 'theme_color': '#C8102E'}
    ver('el manifest trae los datos de la app', {k: m.get(k) for k in pide} == pide, m)
    ver('y apunta a los tres íconos y a la imagen de entrada', sorted((i['src'], i['purpose']) for i in m['icons']) == [('/icons/entrada-768.png', 'maskable'), ('/icons/icon-192.png', 'any'), ('/icons/icon-512.png', 'any'), ('/icons/maskable-432.png', 'maskable')], m['icons'])
    # Así elige Chrome en Android: la imagen que se deja recortar más chica que alcance; si ninguna alcanza, la más grande.
    # El ícono pide 108 dp y la pantalla de entrada 192 dp (de memoria, del código de Chrome); dp x densidad = px.
    rec = {int(i['sizes'].split('x')[0]): i['src'] for i in m['icons'] if i['purpose'] == 'maskable'}; elige = lambda px: rec[min([t for t in rec if t >= px] or [max(rec)])]
    ver('el ícono del celular sigue siendo «Otra» en todas las densidades', all(elige(108 * d) == '/icons/maskable-432.png' for d in (1.5, 2, 2.625, 2.8125, 3, 3.5, 4)))
    ver('la pantalla de entrada usa «Pon Otra by Mundi»', all(elige(192 * d) == '/icons/entrada-768.png' for d in (2.625, 2.8125, 3, 3.5, 4)))
    c = C(); r = c.js("""async()=>{const r={};for(const n of ['manifest','icon','apple-touch-icon']){const u=document.querySelector(`link[rel=${n}]`).href;r[n]=[new URL(u).pathname,(await fetch(u)).status]}return r}""")
    ver('la página enlaza archivos que sí abren', r == {'manifest': ['/manifest.webmanifest', 200], 'icon': ['/icons/icon-192.png', 200], 'apple-touch-icon': ['/icons/icon-192.png', 200]}, r)
    e = c.c.new_cdp_session(c.g).send('Page.getInstallabilityErrors')['installabilityErrors']; e = [x['errorId'] for x in e if x['errorId'] not in ('in-incognito', 'not-from-secure-origin')]      # propios de esta prueba: ventana privada y dirección simulada
    ver('Chrome la acepta para instalar', not e, e); c.cerrar(ver)
    # Se corre el mismo comando que usa Netlify, en una copia aparte, y se mira qué quedó para publicar
    conf = (CARPETA / 'netlify.toml').read_text('utf-8'); orden = re.search(r'^\s*command = "(.*)"$', conf, re.M)[1]
    ver('netlify.toml entrega el manifest con su tipo', bool(re.search(r'for = "/manifest\.webmanifest"\s+\[headers\.values\]\s+Content-Type = "application/manifest\+json"', conf)))
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); shutil.copy(CARPETA / 'manifest.webmanifest', d); shutil.copytree(CARPETA / 'icons', d / 'icons'); (d / 'index.html').write_text('app', 'utf-8'); (d / 'pruebas.py').write_text('', 'utf-8')
        s = subprocess.run(orden, shell=True, cwd=d, capture_output=True, text=True); hay = sorted(str(f.relative_to(d / 'www')) for f in (d / 'www').rglob('*') if f.is_file())
        ver('netlify.toml publica la app, el manifest y los íconos, y nada más', s.returncode == 0 and hay == sorted(['index.html'] + archivos), [hay, s.stderr])

# Un micrófono que hace lo que diga window.__guion: tandas de resultados, error, pausa del video o no terminar nunca
MIC = """window.SpeechRecognition=window.webkitSpeechRecognition=class{
  start(){const g=window.__guion,e=ms=>new Promise(r=>setTimeout(r,ms));if(g.revienta)throw new Error('ocupado');(async()=>{await e(50);this.onstart?.();if(g.pausa){await e(80);__yt.j.forEach(j=>j.s===1&&j.pauseVideo())}
    for(const r of g.r||[]){await e(120);this.onresult?.({results:r.map(t=>Object.assign([{transcript:t,confidence:0}],{isFinal:true}))})}
    if(g.colgado)return;if(g.error)this.onerror?.({error:g.error});await e(80);this.onend?.();if(g.tarde){await e(50);this.onresult?.({results:[[{transcript:g.tarde}]]});this.onend?.()}})()}
  stop(){} abort(){}}"""
def p12(C, ver):
    "Pedir con la voz en el celular"
    api = Buscador(); c = C(w=390, h=760, cel=True, api=api, ajustes={'clave': 'buena'}); c.g.add_init_script(MIC)
    def dictar(ms=1300, **g):
        c.g.reload(); c.esperar(250); c.ritmo('Salsa'); c.js('g=>window.__guion=g', g); c.g.click('#mic'); c.esperar(ms)
        if c.opciones(): assert c.plato(2)['tema'] != 'Borró Cassette', 'entró sin elegirla'; c.tocar(1)
        return c.plato(2)['tema']
    F = 'Maluma borró casete'
    for n, g in [('dictado normal', {'r': [['Maluma'], [F]]}), ('un final vacío no borra lo escuchado', {'r': [[F], ['']]}), ('la frase que llega por partes no se repite', {'r': [['Maluma'], ['Maluma', 'Maluma borró'], ['Maluma', 'Maluma borró', F]]}), ('la frase que llega doble no se repite', {'r': [[F, F]]}), ('un error después de oírte no pierde el pedido', {'r': [[F]], 'error': 'network'}), ('si el celular pausa el video al dictar, vuelve', {'r': [[F]], 'pausa': 1})]:
        s = dictar(**g); ver(n + ': la canción queda en el segundo plato', s == 'Borró Cassette' and 'es la próxima' in c.dice(), [s, c.dice()]); ver(n + ': la primera sigue sonando', c.modo() == 'sonando' and c.js('__yt.j[0].s') == 1 and c.plato(1)['rol'] == 'Suena', c.modo())
    s = dictar(6000, r=[[F]], colgado=1); ver('si el micrófono no termina, se cierra solo y hace el pedido', s == 'Borró Cassette' and not c.js("document.querySelector('#mic').classList.contains('oye')"), [s, c.dice()])
    dictar(r=[[F]], tarde='otra cosa'); ver('lo que llega tarde no repite ni cambia el pedido', c.plato(2)['tema'] == 'Borró Cassette' and c.g.input_value('#texto') == '', c.g.input_value('#texto'))
    for g, d in [({}, 'No te escuché'), ({'error': 'no-speech'}, 'No te escuché'), ({'error': 'network'}, 'sin conexión'), ({'error': 'audio-capture'}, 'otra app'), ({'error': 'aborted'}, 'Se cortó'), ({'error': 'not-allowed'}, 'permiso'), ({'revienta': 1}, 'Se cortó')]:
        dictar(700, **g); ver(f'sin pedido, siempre avisa: {g or "silencio"}', d in c.dice() and c.modo() == 'sonando', c.dice())
    c.js("()=>window.__guion={r:[['pon la bilirrubina'],['pon la',' bilirrubina']]}"); c.g.click('#mic'); c.esperar(1000); ver('en la computadora, los trozos se unen', 'La Bilirrubina' in c.dice() or 'la bilirrubina' in c.dice().lower(), c.dice()); c.cerrar(ver)

def p14(C, ver):
    "Pantalla completa"
    VE = """()=>{const W=innerWidth,H=innerHeight,m=document.querySelector('.mesa').getBoundingClientRect();return {fs:document.fullscreenElement?.className||'',W,H,barra:Math.round(m.height),v:[...document.querySelectorAll('.video')].map(v=>{const b=v.getBoundingClientRect();let t=0;
      for(let i=1;i<10;i++)for(let j=1;j<10;j++){const x=b.left+b.width*i/10,y=b.top+b.height*j/10;if(x<0||x>=W||y<0||y>=H)continue;const e=document.elementFromPoint(x,y);if(!v.contains(e))t++}
      return {w:Math.round(b.width),h:Math.round(b.height),ve:Math.round(100*Math.max(0,Math.min(b.right,W)-Math.max(b.left,0))*Math.max(0,Math.min(b.bottom,H)-Math.max(b.top,0))/(b.width*b.height)),tapa:t}}),
      bot:[...document.querySelectorAll('#mezclar,#pausa,#salir')].map(b=>{const k=b.getBoundingClientRect();return k.height>=44&&k.left>=0&&k.right<=W&&k.bottom<=H&&b.contains(document.elementFromPoint(k.left+k.width/2,k.top+k.height/2))})}}"""
    # Anota, en cada arranque y mientras suena, si el video que suena es el que se ve
    MIRA = """()=>{window.__mal=[];setInterval(()=>{if(!document.fullscreenElement)return;const s=__yt.j.filter(j=>j.s===1);for(const j of s){const b=document.querySelector('#plato'+(j.n+1)+' .video').getBoundingClientRect();if(b.left<-1||b.right>innerWidth+1||b.top<-1||b.bottom>innerHeight+1)__mal.push([Math.round(performance.now()),j.n,document.body.dataset.modo])}},40)}"""
    ve = lambda r: [x['ve'] for x in r['v']]
    for n, w, h, cel in [('celular chico', 360, 640, 1), ('celular acostado', 844, 390, 1), ('laptop', 1280, 620, 0), ('tele', 1920, 1080, 0)]:
        c = C(w=w, h=h, cel=bool(cel), cfg={'dur': 16}, ajustes={'mezcla': 3}); ver(n + ': en la portada no sale el botón', not c.g.is_visible('#grande')); c.ritmo('Salsa'); c.js(MIRA); a = c.plato(1)['tema']; k = len(c.eventos())
        c.g.click('#grande'); c.esperar(400); r = c.js(VE); ver(n + ': se ve grande el que suena', r['fs'] == 'cabina' and ve(r) == [100, 0] and r['v'][0]['w'] == r['W'] and r['v'][0]['h'] >= r['H'] - r['barra'] - 6, r)
        ver(n + ': abrirla no toca la canción', c.modo() == 'sonando' and len(c.eventos()) == k and c.plato(1)['tema'] == a); ver(n + ': los botones caben', all(r['bot']), r['bot'])
        ver(n + ': «Salir» se lee', c.js("getComputedStyle(document.querySelector('#salir')).color") == 'rgb(255, 255, 255)')
        s = c.plato(2)['tema']; c.hasta('cambiando'); c.hasta('sonando'); c.esperar(300); r2 = c.js(VE); ver(n + ': al cambiar sola, se ve la nueva', ve(r2) == [0, 100] and c.plato(2) == {**c.plato(2), 'tema': s, 'rol': 'Suena'} and r2['fs'] == 'cabina', r2)
        c.g.click('#mezclar'); c.hasta('mezclando'); c.esperar(900); r3 = c.js(VE); ver(n + ': en la mezcla a mano se ven los dos', ve(r3) == [100, 100], r3); c.hasta('sonando'); c.esperar(900); r4 = c.js(VE); ver(n + ': y al final queda la que entró', ve(r4) == [100, 0], r4)
        ver(n + ': siempre 200 px o más y sin nada encima', all(x['w'] >= 200 and x['h'] >= 200 and x['tapa'] == 0 for q in (r, r2, r3, r4) for x in q['v']), [r3['v'], r4['v']])
        ver(n + ': nunca suena un video que no se ve', c.js('__mal') == [], c.js('__mal')[:4]); t = c.plato(1)['tema']; c.g.click('#salir'); c.esperar(300); ver(n + ': al salir vuelve la cabina y sigue la canción', c.js('!document.fullscreenElement') and c.modo() == 'sonando' and c.plato(1)['tema'] == t and c.g.is_visible('#texto')); c.cerrar(ver)
    # Desvanecimiento: cada 30 ms, cuánto se ve cada video, si suena y si se pisan
    OP = "()=>{window.__op=[];setInterval(()=>{const v=[...document.querySelectorAll('.video')],b=v.map(x=>x.getBoundingClientRect());__op.push([document.body.dataset.modo,...v.map(x=>+getComputedStyle(x).opacity),...__yt.j.map(j=>j.s),Math.max(0,Math.min(b[0].right,b[1].right)-Math.max(b[0].left,b[1].left)),Math.min(b[0].width,b[1].width,b[0].height,b[1].height)])},30)}"
    c = C(cfg={'dur': 18, 'latencia': 200}, ajustes={'mezcla': 3}); c.ritmo('Salsa'); c.g.click('#grande'); c.esperar(300); c.js(OP); c.g.click('#mezclar'); c.hasta('mezclando'); c.hasta('sonando'); c.esperar(900); o = [x for x in c.js('__op') if x[0] == 'mezclando']; q = [x[1] for x in o]
    ver('en la mezcla a mano, uno se apaga y el otro aparece poco a poco', q[0] > .95 and q[-1] < .1 and o[-1][2] > .95 and len({round(y, 1) for y in q}) >= 8 and all(a >= b - .01 for a, b in zip(q, q[1:])), q[::12]); ver('durante la mezcla los dos nunca se pisan ni bajan de 200 px', all(x[5] < 1 and x[6] >= 200 for x in c.js('__op')), max(x[5] for x in c.js('__op')))
    c.js('__op.length=0'); c.hasta('cambiando'); c.hasta('sonando'); c.esperar(200); o = [x for x in c.js('__op') if x[0] == 'cambiando']; ver('al cambiar sola, la que sale se apaga y la nueva aparece', min(x[2] for x in o if x[4] == 1) < .2 and len({round(x[2], 1) for x in o if x[4] == 1}) >= 6 and c.js('__op').pop()[1] == 1, [x[1:5] for x in o][::10]); ver('la que arranca nunca está invisible', min([x[1] for x in o if x[3] == 1] or [0]) >= .1); c.cerrar(ver)
    c = C(cfg={'dur': 16, 'bloquear': 1}); c.ritmo('Salsa'); c.js(MIRA); c.g.click('#grande'); c.hasta('cambiando'); c.hasta('sonando'); c.esperar(200); ver('si el navegador bloquea un plato, se ve el que quedó sonando', ve(c.js(VE)) == [100, 0] and c.js('__mal') == [], c.js('__mal')[:4]); c.cerrar(ver)
    c = C(cfg={'dur': 16}); c.ritmo('Salsa'); ver('el botón de YouTube, que agranda un solo video, ya no sale', c.js('__yt.j.every(j=>j.fs===0)')); c.js("document.querySelector('#plato1 .video').requestFullscreen()"); c.hasta('cambiando'); c.hasta('sonando'); ver('si aun así un video quedó agrandado solo, al cambiar vuelve la cabina', c.js('!document.fullscreenElement')); c.cerrar(ver)
    c = C(sin_grande=True); c.ritmo('Salsa'); ver('en el iPhone queda el botón de YouTube', not c.g.is_visible('#grande') and c.js('__yt.j.every(j=>j.fs===1)')); c.cerrar(ver)

DOS = """(()=>{const L={isInternal:true,availLeft:0,availTop:0,availWidth:1280,availHeight:680},M={isInternal:false,availLeft:1280,availTop:0,availWidth:1920,availHeight:1080};
      Object.defineProperty(Screen.prototype,'isExtended',{get:()=>true});window.getScreenDetails=async()=>{if(window.__niega)throw new DOMException('no','NotAllowedError');return {screens:[L,M],currentScreen:L}};
      const f=Element.prototype.requestFullscreen;Element.prototype.requestFullscreen=function(o){window.__a=o?.screen===M?'monitor':'aqui';return f.call(this)}})()"""
def p15(C, ver):
    "Dos monitores: videos allá, consola aquí"
    # Dos pantallas de mentira: la de la laptop y un monitor extendido. Lo demás (ventana, pantalla completa) es de verdad.
    def abrir(**k):
        c = C(**k); c.g.add_init_script(DOS); c.g.reload(); c.esperar(300); c.ritmo('Salsa'); return c
    def consola(c):
        with c.c.expect_page() as e: c.g.click('#grande')
        w = e.value; w.on('pageerror', lambda x: c.err.append(str(x))); w.set_viewport_size({'width': 1280, 'height': 640}); c.esperar(500); return w
    c = abrir(cfg={'dur': 30}, ajustes={'mezcla': 3}); a = c.plato(1)['tema']; k = len(c.eventos()); w = consola(c); t = lambda q: w.inner_text(q)
    ver('los videos van al monitor y la canción no se toca', c.js('__a') == 'monitor' and c.js('document.fullscreenElement.className') == 'cabina' and len(c.eventos()) == k and c.modo() == 'sonando' and c.js('__yt.j.length') == 2)
    r = c.js("()=>{const b=document.querySelector('#plato1 .video').getBoundingClientRect();return [b.left,b.top,b.width,innerWidth,b.height,innerHeight]}"); ver('allá solo se ve el video, sin botones', r[0] == r[1] == 0 and r[2] == r[3] and r[5] - r[4] <= 6 and not c.g.is_visible('#mezclar') and not c.g.is_visible('#texto'), r)
    ver('en la consola está todo', all(w.is_visible(q) for q in ('#mezclar', '#pausa', '#fader', '#volumen', '#texto', '#pedir', '#fila li', '[data-efecto=corneta]', '#salir')) and a in t('.consola .cabina') and not w.is_visible('#grande'))
    r = w.evaluate("()=>[document.documentElement.scrollWidth<=innerWidth,...['#mezclar','#pausa','#fader','#salir','#texto','.ir'].map(q=>{const e=document.querySelector(q),b=e.getBoundingClientRect();return b.left>=0&&b.right<=innerWidth&&b.top>=0&&b.bottom<=innerHeight&&e.contains(document.elementFromPoint(b.left+b.width/2,b.top+b.height/2))})]"); ver('todo cabe y se puede tocar', all(r), r)
    w.fill('#texto', 'Despacito'); w.press('#texto', 'Enter'); c.esperar(400); ver('pedir desde la consola pone la próxima sin cortar', 'Despacito' in t('.consola .cabina') and 'es la próxima' in t('#dj') and c.js('__yt.j[0].s') == 1 and c.modo() == 'sonando', t('#dj'))
    w.click('.ir'); c.esperar(700); ver('Ajustes abre ahí mismo', w.url == 'about:blank' and w.evaluate("document.querySelector('#ajustes').getBoundingClientRect().top<innerHeight/2")); w.evaluate("document.querySelector('main').scrollTop=0"); c.esperar(500)
    w.click('#mezclar'); c.hasta('mezclando'); c.esperar(900); ver('mezclar desde la consola: allá se ven los dos', c.js("document.querySelector('.cabina').dataset.ve") == 'los2' and w.evaluate('document.body.dataset.modo') == 'mezclando'); c.hasta('sonando'); c.esperar(200)
    ver('y sigue la que pediste', c.js("document.querySelector('.cabina').dataset.ve") == '1' and 'Despacito' in t('#dj') and w.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--f')") == '1.0000', t('#dj'))
    c.js('__yt.j[1].base=20'); c.hasta('cambiando'); c.hasta('sonando'); c.esperar(200); ver('el cambio automático sigue solo', c.js("document.querySelector('.cabina').dataset.ve") == '0' and w.is_visible('#mezclar')); w.fill('#texto', 'hola'); n = len(c.eventos())
    w.close(); c.esperar(500); ver('si cierras la consola, los controles vuelven y la canción sigue', c.g.is_visible('#mezclar') and c.g.is_visible('#salir') and c.g.input_value('#texto') == 'hola' and c.modo() == 'sonando' and len(c.eventos()) == n)
    c.g.click('#salir'); c.esperar(400); orden = c.js("[...document.body.children].map(e=>e.tagName).filter(x=>/HEADER|MAIN|FOOTER/.test(x)).join()+[...document.querySelectorAll('#pista>*')].map(e=>e.id||e.className).join()+document.querySelectorAll('.plato>.ficha').length"); ver('cada cosa queda en su sitio', orden == 'HEADER,MAIN,FOOTERportada,cabina,fila,ajustes2' and c.g.is_visible('#texto'), orden)
    w = consola(c); w.click('#salir'); c.esperar(500); ver('Cerrar pantalla quita las dos cosas', w.is_closed() and c.js('!document.fullscreenElement') and c.g.is_visible('#mezclar') and c.modo() == 'sonando')
    w = consola(c); c.js('document.exitFullscreen()'); c.esperar(500); ver('con Esc en el monitor también', w.is_closed() and c.g.is_visible('#texto')); c.js('window.__niega=1'); c.g.click('#grande'); c.esperar(500); ver('sin permiso: pantalla completa aquí, y lo explica', c.js('__a') == 'aqui' and len(c.c.pages) == 1 and 'permiso' in c.js("document.querySelector('#aviso').textContent") and c.g.is_visible('#salir')); c.cerrar(ver)
    c = abrir(); c.js("window.open=()=>null"); c.g.click('#grande'); c.esperar(500); ver('si se bloquea la ventana, quedan los botones y avisa', c.g.is_visible('#salir') and 'emergentes' in c.js("document.querySelector('#aviso').textContent")); c.cerrar(ver)

def p16(C, ver):
    "Siete seguidas que no arrancan"
    AVISO = 'No pude poner los videos, revisa la conexión.'
    todas = lambda c: [x for x in [c.plato(1)['tema'], c.plato(2)['tema']] + c.fila() if x and x != 'Aquí espera la próxima']
    red = lambda c, **k: c.js('x=>Object.assign(__cfg,x)', k)
    empieza = lambda c, n: (c.g.click(f'#pared button:has-text("{n}")'), c.hasta('terminado'), c.esperar(200))
    intentadas = lambda c: c.js('__yt.pedidos.map(i=>__p.ARRANQUE.find(t=>t.id===i).t)')
    # Al arrancar, sin conexión
    c = C(cfg={'sinRed': True, 'despierta': 500}); empieza(c, 'Salsa'); q = intentadas(c); f = c.fila()
    ver('sin conexión al arrancar: avisa y no dice que se acabó la fila', c.dice() == AVISO, c.dice()); ver('prueba siete, sin repetir', len(q) == len(set(q)) == 7, q); ver('las siete vuelven a la fila, en su orden', f[:7] == q, [q, f]); ver('y ninguna queda descartada', len(c.js('__p.estilo().todos')) == c.js("__p.ARRANQUE.filter(t=>t.g.includes('salsa')).length"))
    c.esperar(900); ver('la última no arranca sola más tarde', not [e for e in c.eventos() if e[2] == 1] and c.modo() == 'terminado')
    red(c, sinRed=False); c.g.click('#pausa'); c.hasta('sonando'); c.esperar(500); ver('al volver la conexión, Seguir retoma desde la primera', todas(c)[:7] == q and len(set(todas(c))) == len(todas(c)), [q, todas(c)]); c.cerrar(ver)
    # Siete que YouTube no deja: la octava no se pierde
    c = C(cfg={'todosMalos': True}); empieza(c, 'Reguetón'); q = intentadas(c); f = c.fila(); n = c.js("__p.ARRANQUE.filter(t=>t.g.includes('regueton')).length")
    ver('siete sin permiso y quedan canciones: avisa', c.dice() == AVISO, c.dice()); ver('las siete se descartan y las demás siguen en la fila', len(q) == 7 and len(f) == n - 7 > 0 and not set(q) & set(f), [q, f]); red(c, todosMalos=False); c.g.click('#pausa'); c.hasta('sonando'); c.esperar(400); ver('Seguir pone la que no se había probado', c.plato(1)['tema'] == f[0], [f, c.plato(1)]); c.cerrar(ver)
    # Al cambiar sola, con pedidas en la fila
    c = C(cfg={'dur': 16}); c.ritmo('Salsa'); c.pedir('Despacito'); c.pedir('Bailando'); antes = todas(c)[1:]; k = len(c.js('__yt.pedidos')); red(c, sinRed=True); c.hasta('cambiando'); c.hasta('terminado'); c.esperar(200)
    ver('sin conexión al cambiar sola: avisa', c.dice() == AVISO, c.dice()); ver('no se pierde ni se desordena ninguna, ni las pedidas', c.fila()[:len(antes)] == antes and antes[:2] == ['Despacito', 'Bailando'], [antes, c.fila()]); red(c, sinRed=False); c.g.click('#pausa'); c.hasta('sonando'); c.esperar(400); ver('y Seguir pone la pedida', c.plato(1)['tema'] == 'Despacito' and c.plato(2)['tema'] == 'Bailando', todas(c)); ver('sin encimar', encimados(tramos(c.eventos())) == 0); c.cerrar(ver)
    # Una sola lenta: se deja para después
    c = C(cfg={'dur': 16}); c.ritmo('Salsa'); c.pedir('Despacito'); red(c, tardos=['kJQP7kiw5Fk']); c.hasta('cambiando'); c.hasta('sonando'); c.esperar(300); ver('una sola lenta: suena otra y la lenta queda en la fila, una vez', c.plato(2)['rol'] == 'Suena' and c.plato(2)['tema'] != 'Despacito' and todas(c).count('Despacito') == 1, todas(c)); c.cerrar(ver)
    # Un tropiezo del reproductor (error 5) no es falta de permiso
    c = C(cfg={'todosMalos': True, 'codigo': 5}); empieza(c, 'Salsa'); ver('un tropiezo del reproductor no descarta canciones', c.fila()[:7] == intentadas(c) and c.dice() == AVISO, [c.dice(), c.fila()]); c.cerrar(ver)
    # La fila sí se acabó
    c = C(cfg={'todosMalos': True}); c.pedir('https://youtu.be/abcdefghijk', 100); c.hasta('terminado'); c.esperar(200); ver('si de verdad no queda ninguna, dice que se acabó la fila', 'Se acabó la fila' in c.dice() and not c.fila(), c.dice()); c.cerrar(ver)
    # Una sola canción y sin conexión: no se pierde
    c = C(cfg={'sinRed': True}); c.pedir('https://youtu.be/abcdefghijk', 100); c.hasta('terminado'); c.esperar(200); ver('una sola canción lenta: se intenta una vez, avisa y queda en la fila', c.dice() == AVISO and len(c.fila()) == 1 and len(c.js('__yt.pedidos')) == 1, [c.dice(), c.fila()]); c.cerrar(ver)
    # Mezcla a mano
    for como in ('botón', 'mezclador'):
        c = C(); c.ritmo('Salsa'); a = todas(c); red(c, sinRed=True, despierta=500)
        if como == 'botón': c.g.click('#mezclar')
        else: c.g.locator('#fader').evaluate("e=>{e.value=500;e.dispatchEvent(new Event('input'))}")
        c.hasta('mezclando'); c.hasta('sonando'); c.esperar(900); ver(f'mezclar con el {como} sin conexión: sigue la que suena, avisa y no se pierde ninguna', c.modo() == 'sonando' and c.js('__yt.j[0].s') == 1 and c.js('__yt.j[1].s') != 1 and c.dice() == AVISO and todas(c)[:len(a)] == a, [c.modo(), c.dice(), a, todas(c)]); c.cerrar(ver)
    # Los dos platos bloqueados
    c = C(cfg={'dur': 16}); c.ritmo('Salsa'); s = c.plato(2)['tema']; red(c, bloquear='todos'); c.hasta('cambiando'); c.hasta('pausado'); c.esperar(200); ver('si el navegador bloquea los dos platos, pide darle play y no pierde la canción', 'Dale play' in c.dice() and c.plato(1)['tema'] == s, [c.dice(), todas(c)]); c.cerrar(ver)

def p17(C, ver):
    "Elegir entre varias opciones"
    LL = {'clave': 'buena'}; todas = lambda c: [c.plato(2)['tema']] + c.fila(); ids = lambda c: c.js('[...document.querySelectorAll("#opLista button")].map(b=>b.dataset.id)')
    abierta = lambda c: c.g.is_visible('#opciones'); busq = lambda a: a.pedidos.count('search')
    # Una canción, con otra sonando
    api = Buscador(); c = C(api=api, ajustes=LL); c.ritmo('Salsa'); n0 = busq(api); a, espera2, k = c.plato(1)['tema'], c.plato(2)['tema'], len([e for e in c.eventos() if e[1] == 0]); c.pedir('ponme Pedro Navaja'); o = c.opciones()
    ver('una canción: salen varias y no entra ninguna sola', len(o) == 7 and c.plato(2)['tema'] == espera2 and 'Pedro Navaja' not in c.fila(), o)
    ver('cada una con título, canal y duración', o[0] == ['Pedro Navaja', 'Willie Colón & Rubén Blades', '7:23', ''], o[0]); ver('y su miniatura', c.js("()=>[...document.querySelectorAll('#opLista button')].every(b=>b.querySelector('img').src==='https://i.ytimg.com/vi/'+b.dataset.id+'/mqdefault.jpg')"))
    ver('incluye la versión en vivo y deja de última la que no es', any('EN VIVO' in x[0] for x in o) and o[-1][0] == 'Plástico', o); ver('en una canción no sale «Poner varias»', not c.g.is_visible('#opVarias') and c.g.is_visible('#opCerrar')); ver('gasta una sola búsqueda', busq(api) == n0 + 1, busq(api) - n0)
    q = ids(c); c.tocar(3); ver('la que tocas es la próxima', c.js('__yt.j[1].vid') == q[2] and c.opciones()[2][3] == 'Próxima' and 'es la próxima' in c.dice(), [c.dice(), c.opciones()[2]]); ver('la que esperaba queda justo después', c.fila()[0] == espera2, c.fila())
    ver('la que suena no se corta', c.modo() == 'sonando' and c.plato(1)['tema'] == a and len([e for e in c.eventos() if e[1] == 0]) == k); ver('la lista queda abierta', abierta(c))
    c.tocar(1); ver('la segunda que tocas también pasa al disco', c.js('__yt.j[1].vid') == q[0], c.dice()); c.tocar(7); f = c.js('__p.fila().slice(0,2).map(t=>t.id)'); ver('y la tercera; las otras quedan en la fila, en orden y sin perderse', c.js('__yt.j[1].vid') == q[6] and f == [q[2], q[0]] and c.fila()[2] == espera2 and 'queda en la fila' in c.dice(), [f, c.dice()])
    n = len(c.fila()); c.tocar(1); ver('tocar una que ya estaba en la fila la pasa al disco, sin repetirla', c.js('__yt.j[1].vid') == q[0] and c.opciones()[0][3] == 'Próxima' and len(c.fila()) == n and c.js(f"__p.fila().filter(t=>t.id==='{q[0]}').length") == 0, c.dice())
    c.pedir('pausa'); c.hasta('pausado'); ver('una orden no cierra la lista', abierta(c)); c.pedir('sigue'); c.hasta('sonando'); c.g.click('#opCerrar'); ver('«Cerrar» la cierra y no toca la fila', not abierta(c) and len(c.fila()) == n)
    ver('elegir no gasta búsquedas', busq(api) == n0 + 1, busq(api) - n0); c.pedir('pedro navaja'); ver('repetir el pedido tampoco', busq(api) == n0 + 1 and len(c.opciones()) == 7)
    c.pedir('Rubén Blades'); ver('otra búsqueda cambia la lista', c.g.inner_text('#opTitulo') == 'Rubén Blades' and len(c.opciones()) == 8, c.opciones()); c.tocar(2); ver('y la que tocas pasa a ser la próxima, delante de las de antes', c.js('__yt.j[1].vid') == ids(c)[1] and c.js('__p.fila()[0].id') == q[2], c.fila())
    c.g.click('#generos button:has-text("Merengue")'); c.esperar(300); ver('los botones de ritmo siguen igual: entran directo', 'Va merengue' in c.dice(), c.dice()); c.pedir('https://youtu.be/abcdefghijk', 500); ver('un enlace sigue igual: entra directo', not abierta(c) and 'Listo' in c.dice(), c.dice()); c.cerrar(ver)
    # Un artista: Poner varias, y las versiones que quedaban fuera
    api = Buscador(); c = C(api=api, ajustes=LL); c.ritmo('Salsa'); n0 = busq(api); c.pedir('Luis Fonsi'); o = [x[0] for x in c.opciones()]; ver('un artista: ocho opciones, con una en vivo y un remix', len(o) == 8 and sum('En Vivo' in x for x in o) == 1 and sum('Remix' in x for x in o) == 1, o); ver('primero sus canciones, sin repetir', 'Official Video' in o[0] and len(set(o)) == 8 and all('Official' in x for x in o[:6]), o)
    ver('no pone nada hasta que elijas', c.js('__p.estilo().clave') == 'salsa'); c.varias(); e = c.js('__p.estilo().todos.map(t=>t.t)'); ver('«Poner varias» hace lo de antes: todas de fondo, sin repetir canción', c.js('__p.estilo().nombre') == 'Luis Fonsi' and len(e) == len(set(e)) == 11 and set(todas(c)) <= set(e), [e, todas(c)]); ver('todo con una sola búsqueda', busq(api) == n0 + 1, busq(api) - n0); c.cerrar(ver)
    api = Buscador(); c = C(api=api, ajustes=LL); c.pedir('Amor eterno'); o = [x[0] for x in c.opciones()]; ver('si las copias llenan la lista, el remix y la de en vivo entran igual', len(o) == 8 and sum('Remix' in x for x in o) == 1 and sum('en vivo' in x for x in o) == 1, o); c.cerrar(ver)
    # Pocas canciones: la segunda búsqueda de antes se deja para cuando haga falta
    api = Buscador(); c = C(api=api, ajustes=LL); c.pedir('Rubén Blades'); ver('con pocas canciones, ver la lista gasta una búsqueda', busq(api) == 1 and c.modo() == 'portada', busq(api)); c.varias(); c.hasta('sonando'); c.esperar(400); ver('y «Poner varias» completa como antes', busq(api) == 2 and len(c.js('__p.estilo().todos')) == 9, busq(api)); c.cerrar(ver)
    # Nada sonando
    api = Buscador(); c = C(api=api, ajustes=LL); c.pedir('Luis Fonsi'); ver('sin nada sonando: espera a que elijas', c.modo() == 'portada' and len(c.opciones()) == 8); q = ids(c); c.tocar(2); c.hasta('sonando'); c.esperar(400); ver('arranca con la que tocas', c.js('__yt.j[0].vid') == q[1] and c.opciones()[1][3] == 'Suena', c.plato(1)); ver('y después sigue con lo que trajo la misma búsqueda', len(c.fila()) >= 5 and busq(api) == 1, [c.fila(), busq(api)]); c.tocar(4); ver('la siguiente que tocas es la próxima', c.js('__yt.j[1].vid') == q[3]); c.cerrar(ver)
    c = C(api=Buscador(), ajustes=LL, cfg={'dur': 14}); c.pedir('https://youtu.be/abcdefghijk', 100); c.hasta('sonando'); c.pedir('vacía la fila'); c.pedir('Pedro Navaja'); c.hasta('terminado', 60000); c.tocar(1); c.hasta('sonando'); ver('si la fila se acabó, tocar una vuelve a arrancar', c.js("__yt.j.some(j=>j.s===1&&j.vid==='ped00000001')"), c.plato(1)); c.cerrar(ver)
    # Tocar durante la mezcla
    c = C(api=Buscador(), ajustes={**LL, 'mezcla': 3}); c.ritmo('Salsa'); c.pedir('Pedro Navaja'); s = c.plato(2)['tema']; c.g.click('#mezclar'); c.hasta('mezclando'); c.tocar(1, 100); ver('tocar una durante la mezcla no la corta', c.modo() == 'mezclando' and c.plato(2)['tema'] == s, c.modo()); c.hasta('sonando'); c.esperar(300); ver('y queda de próxima al terminar', c.plato(1)['tema'] == 'Pedro Navaja' and c.plato(2)['tema'] == s, [c.plato(1), c.plato(2)]); c.cerrar(ver)
    # Búsquedas guardadas por la versión anterior
    VIEJA = "()=>localStorage.setItem('ponotra.archivo',JSON.stringify({'pedro navaja|':{t:Date.now()-864e5,r:{cancion:true,temas:[{id:'ped00000001',t:'Pedro Navaja',a:'Willie Colón & Rubén Blades',dur:443}]}},'shakira|':{t:Date.now()-864e5,r:{sigue:null,temas:[1,2,3,4,5,6,7,8,9,10].map(i=>({id:'sha0000000'+i%10,t:'Tema '+i,a:'Shakira',dur:200}))}}}))"
    api = Buscador(); c = C(api=api, ajustes=LL); c.js(VIEJA); c.pedir('Pedro Navaja'); ver('una guardada de antes, con una sola canción, no tapa las opciones', len(c.opciones()) == 7 and busq(api) == 1, c.opciones()); c.pedir('shakira'); ver('una de artista guardada de antes sirve sin gastar búsqueda', len(c.opciones()) == 8 and busq(api) == 1 and c.opciones()[0][1] == 'Shakira', c.opciones()[:1]); c.js(VIEJA); api.falla = (403, {'error': {'code': 403, 'errors': [{'reason': 'quotaExceeded'}]}}); c.pedir('Pedro Navaja'); ver('sin búsquedas disponibles, ofrece al menos la guardada', len(c.opciones()) == 1, [c.opciones(), c.dice()]); c.cerrar(ver)
    # Dos búsquedas seguidas: vale la última
    c = C(api=Buscador(), ajustes=LL); c.js("()=>{const f=fetch;let n=0;window.fetch=async(...a)=>{if(String(a[0]).includes('/search')&&!n++)await new Promise(r=>setTimeout(r,900));return f(...a)}}"); c.pedir('Pedro Navaja', 100); c.pedir('Luis Fonsi', 1500); ver('si buscas otra cosa enseguida, quedan las opciones de la última', c.g.inner_text('#opTitulo') == 'Luis Fonsi' and 'Fonsi' in c.opciones()[0][0], c.opciones()[:1]); c.cerrar(ver)
    # Por voz
    c = C(w=390, h=760, cel=True, api=Buscador(), ajustes=LL); c.g.add_init_script(MIC); c.g.reload(); c.esperar(250); c.ritmo('Salsa'); s = c.plato(2)['tema']; c.js("window.__guion={r:[['ponme Luis Fonsi']]}"); c.g.click('#mic'); c.esperar(1300); ver('por voz salen las mismas opciones, con «Poner varias»', len(c.opciones()) == 8 and c.g.is_visible('#opVarias') and c.plato(2)['tema'] == s and c.modo() == 'sonando', c.dice()); c.cerrar(ver)
    # Se ve bien y no tapa los videos
    M = """()=>{const R=e=>document.querySelector(e).getBoundingClientRect(),z=R('#pista'),v=R('.plato.vivo .video'),f=R('#pedido'),o=R('#opciones'),l=document.querySelector('#opLista'),L=l.getBoundingClientRect();let t=0;
      for(let i=1;i<10;i++)for(let j=1;j<10;j++){const x=v.left+v.width*i/10,y=v.top+v.height*j/10;if(y<z.top+1||y>z.bottom-1)continue;const e=document.elementFromPoint(x,y);if(!e||!e.closest('.plato.vivo .video'))t++}
      return {video:Math.round(100*(Math.min(v.bottom,z.bottom)-Math.max(v.top,z.top))/v.height),px:[v.width,v.height],tapa:t,debajo:o.top>=f.bottom-1,cabe:o.bottom<=innerHeight+1&&f.top>=z.bottom-1&&L.height>=68,lista:Math.round(L.height),
        lado:document.documentElement.scrollWidth<=innerWidth&&l.scrollWidth<=l.clientWidth,toca:['#opCerrar','#opVarias','#texto','#pedir'].every(q=>{const b=R(q),e=document.elementFromPoint(b.left+b.width/2,b.top+b.height/2);return b.height>=44&&b.left>=0&&b.right<=innerWidth&&document.querySelector(q).contains(e)}),filas:[...l.querySelectorAll('button')].every(b=>b.scrollWidth<=b.clientWidth&&b.getBoundingClientRect().height>=44)}}"""
    for n, w, h, cel in [('celular chico', 360, 640, 1), ('celular', 390, 760, 1), ('celular acostado', 844, 390, 1), ('tableta', 800, 1180, 1), ('laptop', 1280, 620, 0), ('monitor', 1440, 800, 0), ('tele', 1920, 1080, 0)]:
        c = C(w=w, h=h, cel=bool(cel), api=Buscador(), ajustes={**LL, 'mezcla': 2}); c.ritmo('Salsa'); c.pedir('Luis Fonsi'); r = c.js(M); minimo = 65 if h < 480 else 99
        ver(n + ': la lista va debajo del cuadro, cabe y se puede tocar', r['debajo'] and r['cabe'] and r['lado'] and r['toca'] and r['filas'], r); ver(n + ': no tapa el video que suena', r['tapa'] == 0 and r['video'] >= minimo and min(r['px']) >= 200, r)
        c.tocar(8); ver(n + ': se llega hasta la última', c.opciones()[7][3] == 'Próxima', c.dice()); c.js("document.querySelector('#pista').scrollTop=0"); c.js("document.querySelector('#mezclar').click()"); c.hasta('mezclando'); c.hasta('sonando'); c.esperar(300); r = c.js(M); ver(n + ': al pasar al otro plato, el video sigue a la vista', r['tapa'] == 0 and r['video'] >= 60, r); c.g.click('#opCerrar'); ver(n + ': al cerrar todo vuelve a su lugar', c.js("!('opciones' in document.body.dataset)") and c.g.is_visible('header')); c.cerrar(ver)
    c = C(w=360, h=640, cel=True, api=Buscador(), ajustes=LL); c.pedir('Luis Fonsi'); ver('en la portada también cabe', c.g.is_visible('#opCerrar') and c.js("document.querySelector('#opCerrar').getBoundingClientRect().right<=innerWidth&&document.querySelector('#opLista').getBoundingClientRect().height>=140"))
    c.g.set_viewport_size({'width': 360, 'height': 360}); c.esperar(100); ver('con el teclado abierto se puede seguir escribiendo', c.js("()=>{const b=document.querySelector('#texto').getBoundingClientRect();return b.top>=0&&b.bottom<=innerHeight&&document.querySelector('#texto').contains(document.elementFromPoint(b.left+50,b.top+20))}")); c.cerrar(ver)

def p18(C, ver):
    "Las opciones en la consola del segundo monitor"
    c = C(api=Buscador(), ajustes={'clave': 'buena'}); c.g.add_init_script(DOS); c.g.reload(); c.esperar(300); c.ritmo('Salsa')
    with c.c.expect_page() as e: c.g.click('#grande')
    w = e.value; w.on('pageerror', lambda x: c.err.append(str(x))); w.set_viewport_size({'width': 1280, 'height': 640}); c.esperar(500); video = "()=>{const b=document.querySelector('#plato1 .video').getBoundingClientRect();return [b.left,b.top,b.width,b.height]}"; v0, k = c.js(video), len([e for e in c.eventos() if e[1] == 0])
    w.fill('#texto', 'Luis Fonsi'); w.press('#texto', 'Enter'); c.esperar(500); n = w.locator('#opLista button').count()
    r = w.evaluate("""()=>{const R=q=>document.querySelector(q).getBoundingClientRect(),l=document.querySelector('#opLista');return {debajo:R('#opciones').top>=R('#pedido').bottom-1,cabe:R('#opciones').bottom<=innerHeight+1&&R('#opLista').height>=130,lado:l.scrollWidth<=l.clientWidth&&document.documentElement.scrollWidth<=innerWidth,toca:['#opVarias','#opCerrar','#texto','#mezclar','#pausa'].map(q=>{const b=R(q);return document.querySelector(q).contains(document.elementFromPoint(b.left+b.width/2,b.top+b.height/2))}),zona:getComputedStyle(document.querySelector('#opLista')).display}}""")
    ver('las opciones salen en la consola, debajo del cuadro', n == 8 and r['debajo'] and r['cabe'] and r['lado'], [n, r]); ver('y Mezclar y Pausar quedan a mano', all(r['toca']), r['toca']); ver('allá los videos no cambian', c.js(video) == v0 and not c.g.is_visible('#opciones'), c.js(video))
    w.click('#opLista li:nth-child(2) button'); c.esperar(400); ver('tocar una la deja de próxima sin cortar', 'es la próxima' in w.inner_text('#dj') and w.inner_text('#opLista li:nth-child(2) b') == 'Próxima' and len([e for e in c.eventos() if e[1] == 0]) == k and c.modo() == 'sonando', w.inner_text('#dj'))
    w.close(); c.esperar(500); ver('si cierras la consola, la lista vuelve con los controles', c.js("document.querySelectorAll('#opLista button').length") == 8 and c.js("'opciones' in document.body.dataset")); c.g.click('#salir'); c.esperar(300)
    with c.c.expect_page() as e: c.g.click('#grande')
    w = e.value; w.set_viewport_size({'width': 1280, 'height': 640}); c.esperar(500); ver('y al abrirla otra vez, sigue la lista', w.is_visible('#opLista')); w.click('#opCerrar'); c.esperar(100); ver('«Cerrar» la quita', not w.is_visible('#opciones') and w.evaluate("!('opciones' in document.body.dataset)")); c.cerrar(ver)

def p19(C, ver):
    "El plato que suena se nota: ecualizador"
    # Por plato: si está encendido, si las barras se movieron en 200 ms, el alto (--n), el color de la barra y el del número
    M = """async()=>{const F=[...document.querySelectorAll('.ficha')],B=()=>F.map(f=>[...f.querySelectorAll('.ondas i')].map(i=>getComputedStyle(i).transform).join());const a=B();await new Promise(r=>setTimeout(r,200));const b=B();
      return F.map((f,i)=>({on:f.classList.contains('suena'),mueve:a[i]!==b[i],n:+f.style.getPropertyValue('--n'),barra:getComputedStyle(f.querySelector('.ondas i')).backgroundColor,num:getComputedStyle(f.querySelector('.num')).color}))}"""
    AM = 'rgb(255, 203, 5)'; vivo = lambda x: x['on'] and x['mueve'] and x['barra'] == x['num'] == AM; quieto = lambda x: not x['on'] and not x['mueve'] and AM not in (x['barra'], x['num'])
    c = C(ajustes={'mezcla': 4}); c.ritmo('Salsa'); a, b = c.js(M); ver('salta solo en el plato que suena', vivo(a) and quieto(b), [a, b])
    c.g.click('#pausa'); c.esperar(600); a, b = c.js(M); ver('en pausa se queda quieto', quieto(a) and quieto(b), [a, b]); c.g.click('#pausa'); c.hasta('sonando'); c.esperar(200); ver('al seguir vuelve a saltar', vivo(c.js(M)[0]))
    c.g.click('#mezclar'); c.hasta('mezclando'); c.g.wait_for_function('()=>+document.querySelector("#fader").value>150'); a, b = c.js(M); c.g.wait_for_function('()=>+document.querySelector("#fader").value>800'); d, e = c.js(M)
    ver('en la mezcla saltan los dos', all(map(vivo, (a, b, d, e))), [a, b, d, e]); ver('y uno baja mientras el otro sube', d['n'] < a['n'] and e['n'] > b['n'], [a['n'], d['n'], b['n'], e['n']])
    c.hasta('sonando'); c.esperar(300); a, b = c.js(M); ver('después queda solo el que entró', quieto(a) and vivo(b) and b['n'] == 1, [a, b]); c.cerrar(ver)
    c = C(cfg={'dur': 16}); c.ritmo('Salsa'); c.hasta('cambiando'); c.g.evaluate("()=>{window.__dos=0;const k=setInterval(()=>{if(document.querySelectorAll('.ficha.suena').length>1)__dos++},30)}"); c.hasta('sonando'); c.esperar(300); a, b = c.js(M); ver('en el cambio automático pasa de uno al otro, nunca los dos', c.js('__dos') == 0 and quieto(a) and vivo(b), [c.js('__dos'), a, b]); c.cerrar(ver)
    c = C(cfg={'bloquear': 'todos'}); c.g.click('#pared button:has-text("Salsa")'); c.hasta('pausado'); c.esperar(300); ver('si el video no arrancó, no finge que suena', all(map(quieto, c.js(M)))); c.cerrar(ver)
    c = C(); c.g.emulate_media(reduced_motion='reduce'); c.ritmo('Salsa'); a, b = c.js(M); ver('con las animaciones apagadas en el aparato, se distingue igual', a['on'] and not a['mueve'] and a['barra'] == AM and not b['on'], [a, b]); c.cerrar(ver)
    T = """()=>{const v=[...document.querySelectorAll('.video')].map(e=>e.getBoundingClientRect()),o=[...document.querySelectorAll('.ondas')].map(e=>e.getBoundingClientRect());return {tapa:v.some(a=>o.some(b=>a.left<b.right&&b.left<a.right&&a.top<b.bottom-1&&b.top<a.bottom-1)),cabe:document.documentElement.scrollWidth<=innerWidth&&o.every(b=>b.left>=0&&b.right<=innerWidth&&b.width>120),video:Math.min(...v.map(a=>Math.min(a.width,a.height)))}}"""
    for n, w, h in (('celular chico', 360, 640), ('tableta', 800, 1180), ('laptop', 1280, 620), ('tele', 1920, 1080)):
        c = C(w=w, h=h, cel=w < 1000); c.ritmo('Salsa'); r = c.js(T); ver(n + ': cabe y no tapa los videos', not r['tapa'] and r['cabe'] and r['video'] >= 200, r); c.cerrar(ver)
    c = C(ajustes={'mezcla': 2}); c.g.add_init_script(DOS); c.g.reload(); c.esperar(300); c.ritmo('Salsa')
    with c.c.expect_page() as e: c.g.click('#grande')
    w = e.value; w.set_viewport_size({'width': 1280, 'height': 640}); c.esperar(500); a, b = w.evaluate(M); ver('en la consola también salta el que suena', vivo(a) and quieto(b) and w.is_visible('.suena .ondas'), [a, b]); ver('y en el otro monitor solo se ven los videos', c.js("document.querySelectorAll('.cabina .ondas').length") == 0)
    w.click('#mezclar'); c.hasta('mezclando'); c.hasta('sonando'); c.esperar(300); a, b = w.evaluate(M); ver('al mezclar desde la consola pasa al otro', quieto(a) and vivo(b), [a, b]); w.close(); c.esperar(500); c.g.click('#salir'); c.esperar(400); a, b = c.js(M); ver('al cerrar la consola y salir sigue bien', quieto(a) and vivo(b), [a, b]); c.cerrar(ver)

def p20(C, ver):
    "Tocar y mezclar muchas veces: la que tocas siempre queda en el disco"
    LL = {'clave': 'buena', 'mezcla': 2}; libre = lambda c: 0 if c.plato(2)['rol'] == 'Suena' else 1; disco = lambda c: c.js('n=>__yt.j[n]?.vid', libre(c)); ids = lambda c: c.js('[...document.querySelectorAll("#opLista button")].map(b=>b.dataset.id)')
    def mezclar(c): c.g.click('#mezclar'); c.hasta('mezclando'); c.hasta('sonando'); c.esperar(250)
    c = C(api=Buscador(), ajustes=LL); c.pedir('Rubén Blades'); q = ids(c); c.tocar(1); c.hasta('sonando'); c.esperar(400); mal, dichos = [], []
    for ronda in ((2, 3), (4, 5, 6), (7,), (8, 1), (3, 2, 5), (6, 4)):
        for n in ronda:
            suena = c.js('n=>__yt.j[n].vid', 1 - libre(c))
            if q[n - 1] == suena: continue
            c.tocar(n, 200)
            if disco(c) != q[n - 1] or c.js('n=>__yt.j[n].vid', 1 - libre(c)) != suena: mal.append((ronda, n, c.dice()))
        f = c.js('__p.fila().map(t=>t.id)'); dichos += [f] if len(f) != len(set(f)) or disco(c) in f else []; mezclar(c)
    ver('13 toques y 6 mezclas: ninguna se queda fuera del disco', not mal, mal); ver('ninguna queda repetida en la fila', not dichos, dichos); c.cerrar(ver)
    # Una que ya tocaste vuelve sola como relleno: no debe bloquear el disco
    c = C(api=Buscador(), ajustes=LL); c.pedir('Rubén Blades'); q = ids(c); c.tocar(1); c.hasta('sonando'); c.esperar(400); c.tocar(2); mezclar(c); c.tocar(3); mezclar(c)
    for _ in range(12):
        if disco(c) in q[:3]: break
        mezclar(c)
    ver('(una ya tocada volvió como relleno)', disco(c) in q[:3]); suena = c.js('n=>__yt.j[n].vid', 1 - libre(c)); otra = next(i for i in range(3, 8) if q[i] != suena); c.tocar(otra + 1); ver('con un relleno repetido en el disco, la que tocas lo reemplaza', disco(c) == q[otra], c.dice()); c.cerrar(ver)
    # Un video que YouTube rechaza al dejarlo listo
    c = C(api=Buscador(), ajustes=LL); c.ritmo('Salsa'); c.pedir('Luis Fonsi'); c.tocar(1, 150); c.js('__yt.j[1].e.onError({data:150})'); c.esperar(400); ver('si YouTube no deja poner la que tocaste, lo dice y pone otra', 'no se deja poner' in c.dice() and c.plato(2)['tema'] not in ('', 'Despacito', 'Aquí espera la próxima') and c.modo() == 'sonando', [c.dice(), c.plato(2)]); c.cerrar(ver)
    # Con el mezclador a medio camino los dos discos están ocupados
    for fin, nombre in ((0, 'te arrepientes'), (1000, 'la terminas')):
        c = C(api=Buscador(), ajustes=LL); c.ritmo('Salsa'); c.pedir('Luis Fonsi'); q = ids(c); F = "v=>{const f=document.querySelector('#fader');f.dispatchEvent(new Event('pointerdown'));f.value=v;f.dispatchEvent(new Event('input'))}"; c.js(F, 500); c.esperar(1500); s = c.plato(2)['tema']; c.tocar(2)
        ver(f'en plena mezcla avisa que espera y no toca lo que suena ({nombre})', c.modo() == 'mezclando' and c.plato(2)['tema'] == s and 'cuando termine la mezcla' in c.dice(), c.dice()); c.js(F, fin); c.js("document.querySelector('#fader').dispatchEvent(new Event('change'))"); c.hasta('sonando'); c.esperar(400); ver(f'y al terminar queda en el disco ({nombre})', disco(c) == q[1], [c.plato(1), c.plato(2)]); c.cerrar(ver)

def main():
    global CARPETA
    a = sys.argv[1:]; v = '-v' in a; partes = {int(x) for x in a if x.isdigit()}; arch = [Path(x) for x in a if x.endswith(('.html', '.htm'))]
    if not arch: arch = sorted(Path('.').glob('pon-otra-v*.html'), key=lambda f: int(re.search(r'v(\d+)', f.name)[1]))[-1:]
    if not arch: sys.exit('Dime qué archivo probar: python3 pruebas.py pon-otra-v13.html')
    CARPETA = arch[0].resolve().parent; html = arch[0].read_text('utf-8'); html, n = re.subn(r'\}\s*</script>\s*</body>', lambda _: GANCHO + '\n}\n</script>\n</body>', html); assert n == 1, 'No encontré el final del código para enganchar las pruebas'
    print('Probando', arch[0].name); bien, mal = 0, []
    with sync_playwright() as p:
        nav = abrir_navegador(p)
        for i, f in enumerate((p1, p2, p3, p4, p5, p6, p7, p8, p9, p10, p11, p12, p13, p14, p15, p16, p17, p18, p19, p20), 1):
            if partes and i not in partes: continue
            print(f'{i}. {f.__doc__}', flush=True)
            def ver(nombre, ok, det=''):
                nonlocal bien
                if ok: bien += 1
                else: mal.append(f'{i}. {nombre}')
                if v or not ok: print('   ', 'bien ' if ok else 'FALLA', nombre, '' if ok or det == '' else f'  [{det}]', flush=True)
            try: f(lambda **k: Caso(nav, html, **k), ver)
            except Exception as e: mal.append(f'{i}. se detuvo: {str(e).splitlines()[0]}'); print('    FALLA se detuvo:', str(e).splitlines()[0], flush=True)
        nav.close()
    print(f'\n{bien} bien, {len(mal)} fallas'); [print('  -', m) for m in mal]; sys.exit(bool(mal))
if __name__ == '__main__': main()
