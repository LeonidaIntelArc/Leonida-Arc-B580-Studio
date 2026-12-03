import http.server, json, re, os, shutil, subprocess, threading, urllib.request, zipfile
from datetime import datetime
from pathlib import Path

LA = Path(os.environ["LOCALAPPDATA"]) / "Leonida"
SD = Path(__file__).parent
CP = SD / "studio_config.json"
DEF = {
    "build_root": str(Path(r"C:\Leonida\mandy")),
    "game_exe": r"C:\LeonidaGame\game_scarlett_master.exe",
    "cache_dir": str(LA / "d3d12" / "cache-nan0"),
    "console": "series-s", "res_mode": "lowest_540", "fps": 120, "fullscreen": False, "aspect": "auto",
    "xess_mode": "quality", "framegen": False, "nan_scrub_mode": "2", "inf_zero": True, "store_inf_zero": True,
    "pipeline_book": True, "capture_f9": False, "threads": "6", "auto_backup": True,
    "reflect_most": "0.45", "ambient_floor": "0.08", "ambient_alpha": "3.0"
}
LOGS, LOCK, PROC = [], threading.Lock(), None

def load_c():
    c = dict(DEF)
    if CP.exists():
        try: c.update(json.loads(CP.read_text("utf-8")))
        except Exception: pass
    return c

def save_c(d):
    c = load_c(); c.update(d); CP.write_text(json.dumps(c, indent=2), "utf-8"); return c

def log(m):
    with LOCK:
        LOGS.append(f"[{datetime.now().strftime('%H:%M:%S')}] {m}")
        if len(LOGS) > 500: del LOGS[:100]

def stream(p):
    for l in iter(p.stdout.readline, ""):
        if l.strip(): log(re.sub(r'\x1b\[[0-9;]*m', '', l.rstrip()))
    log(f"Process exited with code {p.wait()}.")

def caches():
    out = []
    for b in (LA / "d3d12", LA):
        if b.exists(): out += [str(x) for x in sorted(b.iterdir()) if x.is_dir() and "cache" in x.name.lower()]
    return out

def cstats(cp):
    p = Path(cp)
    if not p.exists(): return {"exists": False, "gb": 0, "sh": 0, "bk": False}
    tb, sh = 0, 0
    for r, _, fs in os.walk(p):
        for f in fs:
            try:
                tb += (Path(r) / f).stat().st_size
                if "shaders" in r.lower(): sh += 1
            except Exception: pass
    return {"exists": True, "gb": round(tb / (1024**3), 2), "sh": sh, "bk": (p / "pipelines" / "known-pipelines.bin").exists()}

def status():
    c = load_c(); rel = Path(c["build_root"]) / "d3d12" / "target" / "release"
    ffx = (rel / "fidelityfx" / "amd_fidelityfx_framegeneration_dx12.dll").exists()
    xess = (rel / "xess" / "libxess.dll").exists() or (rel / "libxess.dll").exists()
    return {"cfg": c, "caches": caches(), "cs": cstats(c["cache_dir"]), "ffx": ffx, "xess": xess, "exe": (rel / "leonida.exe").exists(), "logs": LOGS[-150:]}

def browse(mode, init=""):
    if mode == "folder":
        cmd = f"Add-Type -AssemblyName System.Windows.Forms;$d=New-Object System.Windows.Forms.FolderBrowserDialog;$d.SelectedPath='{init}';if($d.ShowDialog()-eq'OK'){{Write-Output $d.SelectedPath}}"
    else:
        cmd = "Add-Type -AssemblyName System.Windows.Forms;$f=New-Object System.Windows.Forms.OpenFileDialog;$f.Filter='EXE (*.exe)|*.exe';if($f.ShowDialog()-eq'OK'){Write-Output $f.FileName}"
    return subprocess.run(["powershell.exe", "-NoProfile", "-STA", "-Command", cmd], capture_output=True, text=True).stdout.strip()
def build_env(c):
    e = os.environ.copy()
    e["LEONIDA_GAME_DIR"] = str(Path(c["game_exe"]).parent); e["LEONIDA_CACHE_DIR"] = str(c["cache_dir"])
    e["LEONIDA_DATA_DIR"] = str(LA / "d3d12" / "data"); e["LEONIDA_NAN_SCRUB"] = str(c.get("nan_scrub_mode", "2"))
    e["LEONIDA_NAN_SCRUB_INF"] = "0" if c.get("inf_zero", True) else "1"
    e["LEONIDA_NAN_SCRUB_STORE_INF"] = "0" if c.get("store_inf_zero", True) else "1"
    if c.get("pipeline_book", True): e["LEONIDA_PIPELINE_BOOK"] = "1"
    return e

def warm():
    global PROC
    if PROC and PROC.poll() is None: log("Busy."); return
    c = load_c(); exe = Path(c["build_root"]) / "d3d12" / "target" / "release" / "leonida.exe"
    if not exe.exists(): log("leonida.exe missing."); return
    e = build_env(c); t = str(c.get("threads", "6"))
    def w():
        global PROC
        if cstats(c["cache_dir"])["sh"] < 25000: log("1/2 Translating shaders..."); subprocess.run([str(exe), "shaders"], creationflags=0x08000000, env=e)
        log(f"2/2 Warming pipelines ({t} threads)...")
        PROC = subprocess.Popen([str(exe), "warm", "--jobs", t], creationflags=0x08000000, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", env=e)
        stream(PROC)
    threading.Thread(target=w, daemon=True).start()

def check_patch():
    def w():
        try:
            u = "/".join(["https:", "", "api.github.com", "repos", "ProjectLeonida", "mandy", "commits?per_page=5"])
            r = subprocess.run(["curl.exe", "-fsSL", "--noproxy", "*", "-A", "Studio", u], capture_output=True, text=True, creationflags=0x08000000)
            if r.returncode != 0:
                log("Patch check failed: " + r.stderr.strip()); return
            for x in json.loads(r.stdout):
                dt = x["commit"]["author"]["date"][:10]
                sha = x["sha"][:7]
                msg = x["commit"]["message"].splitlines()[0]
                log(f"[{dt}] {sha} - {msg}")
        except Exception as ex:
            log(f"Patch check failed: {ex}")
    threading.Thread(target=w, daemon=True).start()

def update_build():
    global PROC
    if PROC and PROC.poll() is None: log("Busy."); return
    c = load_c(); tr = Path(c["build_root"])
    def w():
        global PROC
        try:
            tmp = LA / "patch_tmp"; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True, exist_ok=True)
            zf = tmp / "m.zip"; log("Downloading latest ProjectLeonida/mandy...")
            u = "/".join(["https:", "", "github.com", "ProjectLeonida", "mandy", "archive", "refs", "heads", "main.zip"])
            r = subprocess.run(["curl.exe", "-fSL", "--noproxy", "*", "-A", "Mozilla/5.0", "-o", str(zf), u], capture_output=True, text=True, creationflags=0x08000000)
            if r.returncode != 0 or not zf.exists():
                log("Download failed: " + r.stderr.strip()); return
            with zipfile.ZipFile(zf, "r") as z: z.extractall(tmp)
            ex = next(p for p in tmp.iterdir() if p.is_dir()); tr.mkdir(parents=True, exist_ok=True)
            for i in ex.iterdir(): shutil.copytree(i, tr / i.name, dirs_exist_ok=True) if i.is_dir() else shutil.copy2(i, tr / i.name)
            log("Building release binary (cargo build --release)...")
            env_b = os.environ.copy(); env_b["PATH"] = str(Path(os.environ["USERPROFILE"]) / ".cargo" / "bin") + ";" + env_b.get("PATH", "")
            PROC = subprocess.Popen(["cargo", "build", "--release"], cwd=str(tr / "d3d12"), env=env_b, creationflags=0x08000000, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
            stream(PROC)
        except Exception as ex:
            log(f"Update error: {ex}")
    threading.Thread(target=w, daemon=True).start()

def launch(d):
    global PROC
    if PROC and PROC.poll() is None:
        log("Game is already running!")
        return
    c = save_c(d)
    d12 = Path(c["build_root"]) / "d3d12"
    rel = d12 / "target" / "release"
    exe = rel / "leonida.exe"
    ps = (d12 / "scripts" / "play-nvidia.ps1") if (d12 / "scripts" / "play-nvidia.ps1").exists() else (Path(c["build_root"]) / "scripts" / "play-d3d12.ps1")
    log(f"Launching [Cache: {Path(c['cache_dir']).name} | Scrub: Mode {c.get('nan_scrub_mode','2')} | +Inf->0: {c.get('inf_zero',True)}]...")

    def w():
        global PROC
        try:
            e = build_env(c)
            t = str(c.get("threads", "6"))
            e["LEONIDA_PIPELINE_THREADS"] = t
            e["LEONIDA_COMPOSE_NAN"] = "0"
            e["LEONIDA_ACTIVATE_RAYS"] = "0"
            e["LEONIDA_RT_RESOLVE"] = "0"
            e["LEONIDA_BVH_MISS"] = "0"
            e["LEONIDA_AMBIENT_NEAR"] = "1"
            e["LEONIDA_SHOW_AFTER"] = "1"
            e["LEONIDA_LIST_ALIAS_EXACT"] = "1"
            e["LEONIDA_UNDER_WIDE"] = "0"
            e["LEONIDA_LAND_ECHO"] = "0"
            e["LEONIDA_AMBIENT_AIR"] = "0.4"
            e["LEONIDA_AMBIENT"] = "0"
            e["LEONIDA_AMBIENT_ON"] = "0"
            e["LEONIDA_FPS"] = str(c.get("fps", 120))
            e["LEONIDA_AMBIENT_FLOOR"] = str(c.get("ambient_floor", "0.08"))
            e["LEONIDA_REFLECT_MOST"] = str(c.get("reflect_most", "0.45"))
            e["LEONIDA_AMBIENT_ALPHA"] = str(c.get("ambient_alpha", "3.0"))
            if c.get("console", "series-s") == "series-s":
                e["LEONIDA_SERIES_S"] = "1"
            if c.get("xess_mode", "off") != "off":
                e["LEONIDA_OWN_UPSCALER"] = "1"

            ps_parts = [
                f"& '{ps}'",
                f"-Exe '{c['game_exe']}'" if "play-nvidia" in ps.name else f"-Game '{Path(c['game_exe']).parent}'",
                "-NoPrecompile",
                "-NoFrameGen"
            ]
            if "play-d3d12" in ps.name and c.get("console", "series-s") == "series-s":
                ps_parts.append("-SeriesS")
            rm = c.get("res_mode", "lowest_540")
            if rm == "lowest_540":
                ps_parts.append("-Lowest 540")
            elif rm == "lowest_720":
                ps_parts.append("-Lowest 720")
            else:
                ps_parts.append(f"-Resolution {rm}")
            if c.get("fullscreen"):
                ps_parts.append("-Fullscreen")
            if c.get("capture_f9"):
                ps_parts.append("-Capture")

            PROC = subprocess.Popen(
                ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", " ".join(ps_parts)],
                env=e, creationflags=0x08000000, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace"
            )
            stream(PROC)
        except Exception as ex:
            log(f"Launch error: {ex}")

    threading.Thread(target=w, daemon=True).start()

class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path in ("/", "/index.html"):
            b = (SD / "index.html").read_bytes(); self.send_response(200); self.send_header("Content-Type", "text/html; charset=utf-8"); self.end_headers(); self.wfile.write(b)
        elif self.path == "/status":
            b = json.dumps(status()).encode(); self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0)); b = json.loads(self.rfile.read(n).decode()) if n else {}; r = {"ok": True}
        if self.path == "/launch": launch(b)
        elif self.path == "/save_cfg": save_c(b); log("Saved.")
        elif self.path == "/warm": save_c(b); warm()
        elif self.path == "/stop": global PROC; (PROC.terminate() if PROC and PROC.poll() is None else None); PROC = None; subprocess.run(["taskkill", "/F", "/IM", "leonida.exe"], capture_output=True, creationflags=0x08000000); log("Force stopped all processes.")
        elif self.path == "/check_patch": check_patch()
        elif self.path == "/update_build": save_c(b); update_build()
        elif self.path == "/view_logs":
            c1 = LA / "d3d12" / "data" / "7952987A" / "crashes.log"
            if c1.exists(): [log("  " + l) for l in c1.read_text("utf-8", "replace").splitlines()[-15:]]
        elif self.path == "/tdr_fix":
            subprocess.run(["powershell.exe", "-NoProfile", "-Command", "$k='HKLM:\\SYSTEM\\CurrentControlSet\\Control\\GraphicsDrivers';New-ItemProperty -Path $k -Name 'TdrDelay' -Value 20 -PropertyType DWord -Force|Out-Null;New-ItemProperty -Path $k -Name 'TdrDdiDelay' -Value 20 -PropertyType DWord -Force|Out-Null"], creationflags=0x08000000); log("TDR 20s applied.")
        elif self.path == "/open_repo": os.startfile("https" + "://://github.com"); log("Opened ProjectLeonida/mandy GitHub repository.")
        elif self.path == "/open_cache": p = Path(load_c()["cache_dir"]); p.mkdir(parents=True, exist_ok=True); os.startfile(str(p))
        elif self.path == "/browse": r = {"ok": True, "path": browse(b.get("mode", "folder"), b.get("initial", ""))}
        elif self.path == "/backup":
            bk = LA / "SaveBackups" / datetime.now().strftime("backup_%Y%m%d_%H%M%S"); bk.mkdir(parents=True, exist_ok=True)
            for s in (LA / "d3d12" / "data" / "7952987A", LA / "data" / "7952987A"):
                if s.exists(): shutil.copytree(s, bk / s.parent.name, dirs_exist_ok=True)
            log(f"Backup: {bk.name}")
        elif self.path == "/restore":
            bks = sorted((LA / "SaveBackups").glob("backup_*"), reverse=True)
            if bks:
                for sub in ("d3d12", "data"):
                    if (bks[0] / sub).exists(): shutil.copytree(bks[0] / sub, (LA / "d3d12" / "data" / "7952987A") if sub == "d3d12" else (LA / "data" / "7952987A"), dirs_exist_ok=True)
                log(f"Restored: {bks[0].name}")
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(json.dumps(r).encode())

if __name__ == "__main__":
    log("Leonida Arc B580 Studio v2.0 ready.")
    http.server.ThreadingHTTPServer(("localhost", 18492), H).serve_forever()
