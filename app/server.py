"""Server lokal Naskah2Video: menyajikan UI, suara Edge TTS, Gemini, dan render MP4."""
import asyncio, hashlib, json, os, re, shutil, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error, uuid
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs

APP = 'Naskah2Video'

def resource_dir() -> Path:
    base = getattr(sys, '_MEIPASS', None)
    return Path(base) if base else Path(__file__).resolve().parent.parent

WEB = resource_dir() / 'web'
HOME = Path.home()
CFG_DIR = Path(os.environ.get('APPDATA', HOME / '.config')) / APP
OUT_DIR = HOME / 'Videos' / APP
PROJ_DIR = HOME / 'Documents' / APP
TMP = Path(tempfile.gettempdir()) / APP
for d in (CFG_DIR, OUT_DIR, PROJ_DIR, TMP / 'tts'):
    d.mkdir(parents=True, exist_ok=True)
CFG = CFG_DIR / 'config.json'

def load_cfg():
    try:
        return json.loads(CFG.read_text('utf-8'))
    except Exception:
        return {}

def save_cfg(c):
    CFG.write_text(json.dumps(c, indent=2), 'utf-8')

def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return shutil.which('ffmpeg') or 'ffmpeg'

NOWIN = getattr(subprocess, 'CREATE_NO_WINDOW', 0)

def safe_name(s, default='video'):
    s = re.sub(r'[^\w\s-]', '', str(s or '')).strip()
    s = re.sub(r'\s+', ' ', s)
    return (s or default)[:60]

# ---------------- Edge TTS ----------------
def tts_bytes(text: str, voice: str, rate: int) -> bytes:
    key = hashlib.sha1(f'{voice}|{rate}|{text}'.encode()).hexdigest()
    f = TMP / 'tts' / f'{key}.mp3'
    if f.exists() and f.stat().st_size > 0:
        return f.read_bytes()
    import edge_tts

    async def run():
        comm = edge_tts.Communicate(text, voice, rate=f'{rate:+d}%')
        buf = bytearray()
        async for chunk in comm.stream():
            if chunk.get('type') == 'audio':
                buf.extend(chunk['data'])
        return bytes(buf)

    last = None
    for attempt in range(3):
        try:
            data = asyncio.run(run())
            if data:
                f.write_bytes(data)
                return data
        except Exception as e:  # jaringan putus sesaat, coba lagi
            last = e
            time.sleep(1 + attempt)
    raise RuntimeError(f'Edge TTS gagal: {last}')

# ---------------- Gemini ----------------
def gemini(prompt: str, want_json: bool) -> str:
    cfg = load_cfg()
    key = cfg.get('key')
    if not key:
        raise RuntimeError('API key Gemini belum diisi (menu Pengaturan).')
    model = cfg.get('model') or 'gemini-2.5-flash'
    url = f'https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'
    body = {'contents': [{'parts': [{'text': prompt}]}], 'generationConfig': {'temperature': 0.7}}
    if want_json:
        body['generationConfig']['responseMimeType'] = 'application/json'
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={'Content-Type': 'application/json', 'x-goog-api-key': key})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            data = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'Gemini {e.code}: {e.read().decode(errors="ignore")[:400]}')
    try:
        parts = data['candidates'][0]['content']['parts']
        return ''.join(p.get('text', '') for p in parts)
    except Exception:
        raise RuntimeError('Jawaban Gemini kosong: ' + json.dumps(data)[:300])

# ---------------- Render MP4 ----------------
JOBS = {}

class Job:
    def __init__(self, title, w, h, fps):
        self.id = uuid.uuid4().hex[:10]
        self.dir = TMP / f'job_{self.id}'
        self.dir.mkdir(parents=True, exist_ok=True)
        self.title, self.w, self.h, self.fps = title, w, h, fps
        self.lock = threading.Lock()
        self.frames = {}
        self.next = 0
        self.proc = subprocess.Popen([
            ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'image2pipe', '-vcodec', 'mjpeg', '-framerate', str(fps), '-i', '-',
            '-vf', f'scale={w}:{h}', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p',
            str(self.dir / 'video.mp4')], stdin=subprocess.PIPE, stderr=subprocess.PIPE, creationflags=NOWIN)

    def add(self, n, data):
        # frame bisa datang tidak berurutan, tulis sesuai urutan
        with self.lock:
            self.frames[n] = data
            while self.next in self.frames:
                self.proc.stdin.write(self.frames.pop(self.next))
                self.next += 1

    def finish(self):
        self.proc.stdin.close()
        err = self.proc.stderr.read().decode(errors='ignore')
        if self.proc.wait() != 0:
            raise RuntimeError('ffmpeg gagal: ' + err[-400:])
        out = OUT_DIR / f'{safe_name(self.title)} {time.strftime("%Y%m%d-%H%M%S")}.mp4'
        audio = self.dir / 'audio.wav'
        cmd = [ffmpeg_exe(), '-y', '-loglevel', 'error', '-i', str(self.dir / 'video.mp4')]
        if audio.exists():
            cmd += ['-i', str(audio), '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest']
        else:
            cmd += ['-c:v', 'copy']
        cmd += ['-movflags', '+faststart', str(out)]
        r = subprocess.run(cmd, capture_output=True, creationflags=NOWIN)
        if r.returncode != 0:
            raise RuntimeError('Gagal menggabungkan audio: ' + r.stderr.decode(errors='ignore')[-400:])
        shutil.rmtree(self.dir, ignore_errors=True)
        return str(out)

# ---------------- HTTP ----------------
MIME = {'.html': 'text/html; charset=utf-8', '.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.png': 'image/png', '.svg': 'image/svg+xml', '.ico': 'image/x-icon', '.txt': 'text/plain'}

class Handler(BaseHTTPRequestHandler):
    server_version = APP

    def log_message(self, fmt, *args):
        pass

    def send(self, code, body=b'', ctype='application/json'):
        if isinstance(body, (dict, list)):
            body = json.dumps(body).encode()
        elif isinstance(body, str):
            body = body.encode()
        self.send_response(code)
        self.send_header('Content-Type', ctype)
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return self.rfile.read(n) if n else b''

    def jbody(self):
        b = self.body()
        return json.loads(b.decode() or '{}')

    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        try:
            if p == '/api/config':
                c = load_cfg()
                return self.send(200, {'hasKey': bool(c.get('key')), 'model': c.get('model', 'gemini-2.5-flash')})
            if p == '/api/projects':
                items = []
                for f in sorted(PROJ_DIR.glob('*.json'), key=lambda x: x.stat().st_mtime, reverse=True):
                    try:
                        items.append({'file': f.name, 'title': json.loads(f.read_text('utf-8')).get('title') or f.stem})
                    except Exception:
                        pass
                return self.send(200, items)
            if p == '/api/projects/load':
                name = Path(parse_qs(u.query).get('file', [''])[0]).name
                return self.send(200, (PROJ_DIR / name).read_text('utf-8'))
            if p == '/api/ping':
                return self.send(200, {'ok': True})
            # file statis
            rel = 'index.html' if p in ('/', '') else p.lstrip('/')
            f = (WEB / rel).resolve()
            if WEB.resolve() not in f.parents and f != WEB.resolve() / 'index.html' or not f.is_file():
                return self.send(404, 'not found', 'text/plain')
            return self.send(200, f.read_bytes(), MIME.get(f.suffix, 'application/octet-stream'))
        except Exception as e:
            return self.send(500, str(e), 'text/plain')

    def do_POST(self):
        p = urlparse(self.path).path
        q = parse_qs(urlparse(self.path).query)
        try:
            if p == '/api/tts':
                d = self.jbody()
                voice = d.get('voice') or 'id-ID-ArdiNeural'
                if not re.fullmatch(r'[a-zA-Z]{2,3}-[A-Z]{2}-\w+Neural', voice):
                    return self.send(400, 'suara tidak dikenal', 'text/plain')
                return self.send(200, tts_bytes(str(d.get('text', ''))[:2000], voice, int(d.get('rate', 0))), 'audio/mpeg')
            if p == '/api/gemini':
                d = self.jbody()
                return self.send(200, {'text': gemini(str(d.get('prompt', '')), bool(d.get('json')))})
            if p == '/api/config':
                d = self.jbody()
                c = load_cfg()
                if d.get('key'):
                    c['key'] = d['key'].strip()
                if d.get('model'):
                    c['model'] = d['model'].strip()
                save_cfg(c)
                return self.send(200, {'ok': True})
            if p == '/api/projects/save':
                d = self.jbody()
                name = safe_name(d.get('title'), 'proyek') + '.json'
                (PROJ_DIR / name).write_text(json.dumps(d.get('data', {}), ensure_ascii=False), 'utf-8')
                return self.send(200, {'file': name})
            if p == '/api/render/start':
                d = self.jbody()
                j = Job(d.get('title'), int(d.get('w', 1080)), int(d.get('h', 1920)), int(d.get('fps', 30)))
                JOBS[j.id] = j
                return self.send(200, {'id': j.id})
            m = re.fullmatch(r'/api/render/(audio|frame|finish)/(\w+)', p)
            if m:
                j = JOBS.get(m.group(2))
                if not j:
                    return self.send(404, 'job tidak ada', 'text/plain')
                if m.group(1) == 'audio':
                    (j.dir / 'audio.wav').write_bytes(self.body())
                    return self.send(200, {'ok': True})
                if m.group(1) == 'frame':
                    j.add(int(q.get('n', ['0'])[0]), self.body())
                    return self.send(200, {'ok': True})
                out = j.finish()
                JOBS.pop(j.id, None)
                return self.send(200, {'path': out})
            if p == '/api/open':
                path = Path(self.jbody().get('path', ''))
                if os.name == 'nt':
                    subprocess.Popen(['explorer', '/select,', str(path)])
                else:
                    subprocess.Popen(['xdg-open', str(path.parent)])
                return self.send(200, {'ok': True})
            return self.send(404, 'not found', 'text/plain')
        except Exception as e:
            return self.send(500, str(e), 'text/plain')

def serve(port=47615):
    # port tetap supaya pengaturan di browser (logo, suara) tidak hilang tiap buka aplikasi
    try:
        httpd = ThreadingHTTPServer(('127.0.0.1', port), Handler)
    except OSError:
        httpd = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd
