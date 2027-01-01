# -*- coding: utf-8 -*-
"""
FLIXORA - Programme PC
fait par math_0235

Tu mets tout dans le dossier « Mettez vos films et séries » (sur le Bureau),
et l'appli FLIXORA du téléphone le récupère toute seule sur le même Wi-Fi.

    Mettez vos films et séries/
        Interstellar.mp4                 <- une vidéo seule = un film
        Inception (2010)/                <- un dossier avec une vidéo = un film
            film.mkv
            affiche.jpg                  <- affiche (facultatif)
        Stalk/                           <- un dossier avec plusieurs vidéos = une série
            affiche.jpg
            Saison 1/
                Stalk S01E01.mp4
                Stalk S01E02.mp4
            Saison 2/
                Episode 1.mp4
"""
import os
import sys
import re
import json
import time
import queue
import socket
import shutil
import random
import secrets
import hmac
import hashlib
import threading
import base64
import asyncio
import subprocess
import urllib.parse
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

APP_NAME = "FLIXORA"
BUILD = 0          # remplacé par GitHub à chaque version (ne pas toucher)
REPO = "matheo7-frz/FLIXORA"
# clé publique de math_0235 : seule une mise à jour signée avec SA clé secrète est acceptée
PUB_N = ("BA33E7DDC7F639A5E81AF01CE1B339B36B3FB9673C85248DA69FB25A1AC8EE6DE8FDEDD46231B0667D40508C3D6E5D8F3079278D54F6DAAF6B0D80FA4AB81B78B4F7BFFE35EB0DB10D880ED8EC5E85515DAB32949256072F2C534D93B5AE3F5B9D647EDBBA29A8A5F1A7D2A815C3D9E63D0A1C6DD43429742D8C91FF1133A4B589ECCD84B0E8828B0B451103D82931EC4D676F7A20BA96604AEC4C93C9934413456E1149BAE0439B1B2A049EB5E4EAFE38D4045DAF84A3C19A23BD34957991EE68E5730FDE90C9EB2D96F502634EF5F7F3B8626262AD392625A72D39AA7E683DAA8BA5E7D7355A4D567E4ECFA838B43C47CEC5854E5CAC878E7D21D488038A65945206C3768E6E932B9B07F7FD43243F8DE42B374AC1DDB7846F323B5DDE8383D10B0F569B429CC88ED72C512626E0FA07FFA6378CF6B5DA53F6F2F576DB5988FB87A79BB75212F7377E8151E962F85681BA751279D1F1B6D4E2299B64836EC197C305D51D306FC23E5A4BE95CB429994BCF2FE91B6BEDFC3F475BAC8B751CBF")
PUB_E = 65537
PORT = 8787
DISCOVERY_PORT = 8788
VIDEO_EXT = {".mp4", ".mkv", ".m4v", ".webm", ".mov", ".avi", ".ts", ".3gp", ".3g2", ".wmv", ".asf", ".flv", ".f4v",
             ".mpg", ".mpeg", ".mpe", ".m2v", ".vob", ".m2ts", ".mts", ".tp", ".trp", ".ogv", ".divx", ".xvid",
             ".rm", ".rmvb", ".dv", ".mxf", ".qt", ".wtv", ".dvr-ms", ".mjpeg", ".h264", ".hevc", ".y4m"}
WEB_EXT = {".mp4", ".m4v", ".mov", ".webm", ".mkv"}      # boîtes que les téléphones et navigateurs savent ouvrir
AUDIO_EXT = {".mp3", ".m4a", ".aac", ".flac", ".wav", ".ogg", ".opus"}
# dossiers spéciaux : tes vidéos perso et ta musique (lue comme des vidéos dans l'appli)
VIDEO_DIRS = ("vidéos", "videos", "vidéo", "video", "mes vidéos", "mes videos", "clips")
MUSIC_DIRS = ("musique", "musiques", "music", "ma musique", "sons", "son")
IMG_EXT = [".jpg", ".jpeg", ".png", ".webp"]
POSTER_NAMES = ["affiche", "poster", "cover", "folder", "jaquette", "image"]

BASE = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE, "flixora_config.json")
IS_WIN = sys.platform.startswith("win")
NO_WINDOW = 0x08000000 if IS_WIN else 0


# ----------------------------------------------------------------- appli PC (même écran que le téléphone)
WEB_HTML_B64 = ""   # rempli par GitHub à chaque version (ne pas toucher)
WEB_TV_B64 = ""     # version télé légère (rempli par GitHub)
WEB_LOGO_B64 = ""   # idem
WEB_ICO_B64 = ""    # idem (icône de l'appli PC)


def app_url():
    return "http://127.0.0.1:%d/app" % PORT


def open_app_window():
    """ouvre FLIXORA dans sa propre fenêtre (Edge ou Chrome en mode appli), sinon dans le navigateur"""
    cands = []
    for env in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        root = os.environ.get(env, "")
        if root:
            cands.append(os.path.join(root, "Microsoft", "Edge", "Application", "msedge.exe"))
            cands.append(os.path.join(root, "Google", "Chrome", "Application", "chrome.exe"))
    for c in cands:
        if os.path.isfile(c):
            try:
                subprocess.Popen([c, "--app=" + app_url(), "--start-maximized"])
                return
            except Exception:
                pass
    import webbrowser
    webbrowser.open(app_url())


def server_running():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/ping" % PORT, timeout=1.5) as r:
            return b"FLIXORA" in r.read()
    except Exception:
        return False


def make_app_shortcuts():
    """icône « FLIXORA » sur le Bureau et dans le menu Démarrer (ouvre FLIXORA PC ;
    l'appli pour regarder sur le PC a été retirée, on regarde sur le téléphone)"""
    if not IS_WIN:
        return
    import base64
    ico = os.path.join(BASE, "flixora.ico")
    if WEB_ICO_B64:
        try:
            new = base64.b64decode(WEB_ICO_B64)
            old = open(ico, "rb").read() if os.path.isfile(ico) else b""
            if old != new:                  # nouveau logo : l'icône du Bureau change aussi
                with open(ico, "wb") as f:
                    f.write(new)
        except Exception:
            pass
    pyw = sys.executable
    if pyw.lower().endswith("python.exe"):
        pyw = pyw[:-10] + "pythonw.exe"
    q = lambda t: t.replace("'", "''")
    ps = (
        "$w=New-Object -ComObject WScript.Shell;"
        "$dirs=@([Environment]::GetFolderPath('Desktop'),[Environment]::GetFolderPath('Programs'));"
        "foreach($d in $dirs){$o=Join-Path $d 'FLIXORA.lnk';if(Test-Path $o){Remove-Item $o -Force};"
        "$s=$w.CreateShortcut((Join-Path $d 'FLIXORA PC.lnk'));"
        "$s.TargetPath='%s';$s.Arguments='\"%s\"';$s.WorkingDirectory='%s';"
        "$s.IconLocation='%s';$s.Description='FLIXORA';$s.Save()}"
        % (q(pyw), q(os.path.abspath(__file__)), q(BASE), q(ico if os.path.isfile(ico) else pyw))
    )
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps], creationflags=NO_WINDOW)
    except Exception:
        pass


def web_files():
    """(html, logo) de l'appli : intégrés au programme, ou lus depuis le projet pour tester"""
    import base64
    if WEB_HTML_B64:
        return base64.b64decode(WEB_HTML_B64), base64.b64decode(WEB_LOGO_B64)
    d = os.path.join(BASE, "..", "android", "app", "src", "main", "assets", "web")
    try:
        with open(os.path.join(d, "index.html"), "rb") as f:
            html = f.read()
        with open(os.path.join(d, "logo.png"), "rb") as f:
            logo = f.read()
        return html, logo
    except OSError:
        return b"<h1>FLIXORA</h1><p>Interface introuvable.</p>", b""


class TvHls:
    """FLIXORA TV : lecture en HLS (petits morceaux de 4 s) pour les télés qui ne lisent ni MKV, ni HEVC, ni la conversion directe.
    ffmpeg prépare les morceaux pendant qu'on regarde ; tout est effacé quand la télé arrête."""

    def __init__(self, app):
        self.app = app
        self.lock = threading.Lock()
        self.ses = {}        # clé → {"proc", "dir", "last", "vid", "t"}

    def _root(self):
        d = os.path.join(self.app.library.cache_dir, "hls")
        if not getattr(self, "_wiped", False):
            self._wiped = True
            shutil.rmtree(d, ignore_errors=True)         # restes d'une ancienne séance
        os.makedirs(d, exist_ok=True)
        return d

    def clean(self, keep=None):
        now = time.time()
        with self.lock:
            for k in list(self.ses):
                s_ = self.ses[k]
                if k != keep and (now - s_["last"] > 90 or (keep and s_.get("ip") == self.ses.get(keep, {}).get("ip"))):
                    try:
                        s_["proc"].kill()
                    except Exception:
                        pass
                    shutil.rmtree(s_["dir"], ignore_errors=True)
                    self.ses.pop(k, None)

    def info(self, src):
        try:
            fp = find_tool("ffprobe")
            return (probe_cached(self.app.upscaler, fp, src) if fp and self.app.upscaler else {}) or {}
        except Exception:
            return {}

    @staticmethod
    def tv_ok(info, path=None):
        """vidéo que la télé sait décoder telle quelle : H.264 8 bits, image non entrelacée, 1080p et 30 images/s au plus"""
        return bool(info) and info.get("codec") == "h264" and not video_needs_fix(info) and 0 < int(info.get("h") or 0) <= 1088 \
            and int(info.get("w") or 0) <= 1920 and float(info.get("fps") or 0) <= 30.5

    def _enc(self, info, hw):
        """1080p de très bonne qualité, réglé pour les décodeurs des télés (H.264 High 4.0, 30 images/s au plus)"""
        fps = float(info.get("fps") or 0)
        rate = (["-r", "%g" % (round(fps / 2 * 1000) / 1000)] if fps > 30.5 else [])
        inter = info.get("fo") in ("tt", "bb", "tb", "bt")
        vf = ("yadif=0:-1:0," if inter else "") + "scale=-2:'min(1080,ih)':flags=lanczos," + ("format=nv12" if hw == "h264_qsv" else "format=yuv420p")
        com = ["-vf", vf] + rate + ["-g", "60", "-keyint_min", "60", "-profile:v", "high"]
        if hw == "h264_nvenc":
            return com + ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "20", "-b:v", "7M",
                          "-maxrate", "12M", "-bufsize", "16M", "-level", "4.0", "-bf", "2", "-spatial-aq", "1"]
        if hw == "h264_qsv":
            return com + ["-c:v", "h264_qsv", "-preset", "medium", "-global_quality", "21", "-maxrate", "12M", "-bufsize", "16M",
                          "-look_ahead", "0", "-level", "40"]
        if hw == "h264_amf":
            return com + ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "vbr_peak", "-b:v", "8M", "-maxrate", "12M",
                          "-bufsize", "16M", "-level", "4.0"]
        return com + ["-c:v", "libx264", "-preset", "veryfast", "-tune", "film", "-crf", "20", "-maxrate", "12M", "-bufsize", "16M",
                      "-level", "4.0", "-sc_threshold", "0", "-threads", str(max(2, (os.cpu_count() or 4) - 1))]

    def start(self, vid, t, ip, mode="enc"):
        """mode « copy » : image d'origine sans rien réencoder (H.264 que la télé sait lire) ;
        mode « enc » : 1080p réencodé (carte graphique si possible, sinon processeur)"""
        key = "%s_%d_%s" % (vid, int(t), mode)
        with self.lock:
            s_ = self.ses.get(key)
            if s_ and s_["proc"].poll() is None or (s_ and os.path.isfile(os.path.join(s_["dir"], "index.m3u8"))):
                s_["last"] = time.time()
                return key
        src = self.app.library.media.get(vid)            # toujours l'original : la meilleure image possible
        ff = find_tool("ffmpeg")
        if not src or not ff:
            return None
        d = os.path.join(self._root(), key)
        info = self.info(src)
        tries = []
        if mode == "copy":
            tries.append(["-c:v", "copy"])
        else:
            up = self.app.upscaler
            try:
                if up:
                    up._detect(ff)
            except Exception:
                pass
            hw = getattr(up, "hw", "") or ""
            if hw:
                tries.append(self._enc(info, hw))
            tries.append(self._enc(info, ""))
        proc = None
        for vcodec in tries:
            shutil.rmtree(d, ignore_errors=True)
            os.makedirs(d, exist_ok=True)
            cmd = [ff, "-v", "error", "-ss", str(max(0, t)), "-i", ff_source(src), "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(src)] + vcodec + [
                "-af", "aresample=async=1:first_pts=0", "-c:a", "aac", "-ac", "2", "-b:a", "192k", "-ar", "48000",
                "-f", "hls", "-hls_time", "4", "-hls_list_size", "0", "-hls_playlist_type", "event",
                "-hls_segment_filename", os.path.join(d, "s%05d.ts"), os.path.join(d, "index.m3u8")]
            try:
                proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
            except Exception:
                proc = None
                continue
            for _ in range(40):                                    # la carte graphique refuse ? on le voit tout de suite
                if proc.poll() is not None or os.path.isfile(os.path.join(d, "s00000.ts")):
                    break
                time.sleep(0.1)
            if proc.poll() is None or proc.returncode == 0:
                break
            proc = None
        if not proc:
            return None
        with self.lock:
            self.ses[key] = {"proc": proc, "dir": d, "last": time.time(), "vid": vid, "t": t, "ip": ip}
        self.clean(keep=key)
        return key

    def playlist(self, key, code):
        s_ = self.ses.get(key)
        if not s_:
            return None
        pl = os.path.join(s_["dir"], "index.m3u8")
        for _ in range(400):                                       # 40 s au plus pour les premiers morceaux
            try:
                with open(pl, "r", encoding="utf-8") as f:
                    txt = f.read()
                if txt.count(".ts") >= 2 or "#EXT-X-ENDLIST" in txt:
                    break
            except OSError:
                pass
            if s_["proc"].poll() is not None and not os.path.isfile(pl):
                return None
            time.sleep(0.1)
        else:
            return None
        s_["last"] = time.time()
        c = urllib.parse.quote(code)
        return re.sub(r"^(s\d+\.ts)$", lambda m: "/hls/%s/%s?c=%s" % (key, m.group(1), c), txt, flags=re.M)

    def segment(self, key, name):
        s_ = self.ses.get(key)
        if not s_ or not re.match(r"^s\d{5}\.ts$", name):
            return None
        s_["last"] = time.time()
        p = os.path.join(s_["dir"], name)
        for _ in range(100):
            if os.path.isfile(p):
                return p
            time.sleep(0.1)
        return None


def web_tv():
    """FLIXORA TV : page légère pour les télés (même les vieilles télés LG de 2014)"""
    import base64
    if WEB_TV_B64:
        return base64.b64decode(WEB_TV_B64)
    try:
        with open(os.path.join(BASE, "tv.html"), "rb") as f:
            return f.read()
    except OSError:
        return None


# ----------------------------------------------------------------- config
FOLDER_NAME = "Mettez vos films et séries"


def default_folder():
    # hors de OneDrive : sinon OneDrive enverrait tous les films sur internet
    return os.path.join(os.path.expanduser("~"), FOLDER_NAME)


def make_desktop_shortcut(folder):
    """raccourci du dossier des films sur le Bureau ET à côté de LANCER_FLIXORA_PC (Windows)"""
    if not IS_WIN:
        return
    q = lambda t: t.replace("'", "''")
    ps = (
        "$t='%s';$n='%s.lnk';"
        "foreach($d in @([Environment]::GetFolderPath('Desktop'),'%s')){"
        "$l=Join-Path $d $n;"
        "if(-not (Test-Path $l)){$s=(New-Object -ComObject WScript.Shell).CreateShortcut($l);"
        "$s.TargetPath=$t;$s.Save()}}" % (q(folder), q(FOLDER_NAME), q(BASE))
    )
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", ps],
                         creationflags=NO_WINDOW)
    except Exception:
        pass


OWNER_DISCORD = "1538670851900309545"     # compte Discord de math_0235 : le seul propriétaire (inviter, gérer les accès)


def load_config():
    cfg = {}
    # fichier abîmé (coupure de courant…) : on reprend la copie de secours, pour ne perdre ni clés ni invités
    for path in (CONFIG_FILE, CONFIG_FILE + ".bak"):
        try:
            with open(path, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            if isinstance(cfg, dict) and cfg:
                break
        except Exception:
            cfg = {}
    if not isinstance(cfg, dict):
        cfg = {}
    cfg.setdefault("folder", default_folder())
    # ancienne version : dossier créé dans OneDrive. S'il est encore vide, on le sort de OneDrive.
    old = cfg["folder"]
    if "onedrive" in old.lower() and old != default_folder():
        has_video = False
        for _r, _d, files in os.walk(old):
            if any(is_video(f) for f in files):
                has_video = True
                break
        if not has_video:
            cfg["folder"] = default_folder()
            try:
                os.rmdir(old)
            except Exception:
                pass
    cfg.setdefault("code", "%04d" % random.randint(0, 9999))
    # chaque téléphone relié ou invité a SA clé, qui ne change jamais : il reste connecté pour toujours
    # (même si tu changes le code du PC). Les téléphones déjà reliés avec le code actuel le gardent comme clé.
    cfg["owner_acc"] = OWNER_DISCORD
    if not isinstance(cfg.get("keys"), dict):
        cfg["keys"] = {cfg["code"]: {"who": "Téléphones déjà reliés", "t": time.time()}}
    for _k, _v in cfg["keys"].items():
        if isinstance(_v, dict) and not _v.get("kind"):
            _v["kind"] = "invite" if str(_v.get("who", "")).startswith("Invité") else "pair"
    return cfg


_CFG_LOCK = threading.Lock()
_SEND_LOCK = threading.Lock()
_STORE_LOCK = threading.Lock()


PERSO_FILE = os.path.join(BASE, "flixora_perso.json")
PERSO_DIR = os.path.join(BASE, "affiches")
GENRE_LIST = ["Action", "Aventure", "Animation", "Animé", "Comédie", "Comédie dramatique", "Crime", "Documentaire",
              "Drame", "Famille", "Fantastique", "Guerre", "Historique", "Horreur", "Jeunesse", "Musique", "Mystère",
              "Policier", "Romance", "Science-fiction", "Sport", "Super-héros", "Thriller", "Western"]
_PERSO = {"data": None}


def perso():
    """tes choix à toi : genres et affiches de chaque titre, et affiches automatiques oui/non"""
    if _PERSO["data"] is None:
        try:
            with open(PERSO_FILE, encoding="utf-8") as f:
                _PERSO["data"] = json.load(f)
        except Exception:
            _PERSO["data"] = {}
        _PERSO["data"].setdefault("titles", {})
        _PERSO["data"].setdefault("auto_posters", True)
    return _PERSO["data"]


def perso_save():
    try:
        tmp = PERSO_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(perso(), f, ensure_ascii=False, indent=1)
        os.replace(tmp, PERSO_FILE)
    except Exception:
        pass


def yt_id(url):
    """identifiant d'une vidéo YouTube à partir de son lien (watch?v=, youtu.be/, shorts/)"""
    m = re.search(r"(?:v=|youtu\.be/|shorts/|embed/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else ""


def perso_key(it):
    return ("serie" if it.get("type") == "serie" else "film") + "|" + norm(it.get("title", ""))


def perso_set(it, genres=None, img_src=None, reset_img=False):
    """enregistre tes choix pour un titre ; l'image est copiée dans le dossier « affiches » (rien n'est déplacé)"""
    t = perso()["titles"].setdefault(perso_key(it), {"title": it.get("title", "")})
    if genres is not None:
        t["genres"] = [g for g in genres if g]
    if reset_img:
        t.pop("img", None)
    elif img_src:
        os.makedirs(PERSO_DIR, exist_ok=True)
        ext = os.path.splitext(img_src)[1].lower() or ".jpg"
        dst = os.path.join(PERSO_DIR, hashlib.sha1(perso_key(it).encode("utf-8")).hexdigest()[:16] + ext)
        shutil.copyfile(img_src, dst)
        t["img"] = dst
    if not t.get("genres") and not t.get("img") and "genres" not in t and not t.get("yt"):
        perso()["titles"].pop(perso_key(it), None)
    perso_save()


REVIEWS_FILE = os.path.join(BASE, "flixora_avis.json")
_REV_LOCK = threading.Lock()
_REV = {"data": None}


def _reviews():
    if _REV["data"] is None:
        try:
            with open(REVIEWS_FILE, encoding="utf-8") as f:
                _REV["data"] = json.load(f)
        except Exception:
            _REV["data"] = {}
    return _REV["data"]


# ---------------------------------------------------------------- Atelier boutique
# Les cadres que math_0235 ajoute dans FLIXORA Server : une image, un nom, un prix, une case.
SHOP_DIR = os.path.join(BASE, "flixora_boutique")
SHOP_FILE = os.path.join(SHOP_DIR, "boutique.json")
SHOP_COLLS = ["Noël", "Démon", "Pâques", "Halloween", "Saint-Valentin", "Cinéma", "Cosmos", "Paradis & Enfer"]
_shop_lock = threading.Lock()
_shop_cache = {"v": None, "data": None}


def shop_load():
    try:
        with open(SHOP_FILE, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            d.setdefault("v", 1)
            d.setdefault("items", [])
            return d
    except Exception:
        pass
    return {"v": 1, "items": []}


def shop_save(d):
    os.makedirs(SHOP_DIR, exist_ok=True)
    d["v"] = int(d.get("v", 1)) + 1
    tmp = SHOP_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tmp, SHOP_FILE)


def _shop_mask(img, col):
    from PIL import ImageChops
    r, g, b = img.split()
    m = r.point(lambda v: 255 if v == col[0] else 0)
    m = ImageChops.multiply(m, g.point(lambda v: 255 if v == col[1] else 0))
    return ImageChops.multiply(m, b.point(lambda v: 255 if v == col[2] else 0))


def shop_cutout(src, dst):
    """Détoure le cadre : fond et rond du milieu deviennent transparents, le rond est mis à la taille de la photo."""
    from PIL import Image, ImageDraw, ImageFilter, ImageChops
    im = Image.open(src)
    try:
        im.seek(0)
    except Exception:
        pass
    alpha_in = im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info)
    im = im.convert("RGBA")
    w0, h0 = im.size
    if max(im.size) > 1400:
        k = 1400.0 / max(im.size)
        im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    w, h = im.size
    S = (255, 0, 255)
    if alpha_in and im.getextrema()[3][0] < 20:
        # image déjà transparente : on garde sa transparence
        a = im.split()[3]
        work = Image.new("RGB", (w, h), (0, 0, 0))
        work.paste((255, 255, 255), mask=a.point(lambda v: 255 if v > 40 else 0))
        ImageDraw.floodfill(work, (w // 2, h // 2), S, thresh=10)
        hole = _shop_mask(work, S)
        alpha = a
    else:
        rgb = im.convert("RGB")
        out = rgb.copy()
        for xy in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
            if out.getpixel(xy) != S:
                ImageDraw.floodfill(out, xy, S, thresh=45)
        outside = _shop_mask(out, S)
        mid = rgb.copy()
        ImageDraw.floodfill(mid, (w // 2, h // 2), S, thresh=45)
        hole = _shop_mask(mid, S)
        bg = ImageChops.lighter(outside, hole).filter(ImageFilter.MaxFilter(5))
        alpha = ImageChops.invert(bg).filter(ImageFilter.GaussianBlur(1.2))
    bb = hole.getbbox()
    if bb:
        cx, cy = (bb[0] + bb[2]) / 2.0, (bb[1] + bb[3]) / 2.0
        r = ((bb[2] - bb[0]) + (bb[3] - bb[1])) / 4.0
    if not bb or r < w * 0.1 or r > w * 0.46:
        cx, cy, r = w / 2.0, h / 2.0, w * 284.4 / 1024     # rond pas trouvé : on suppose le gabarit FLIXORA
    C = 1400
    s = 284.4 / r

    def place(fr, size):
        fr = fr.convert("RGBA")
        if fr.size != (w, h):
            fr = fr.resize((w, h), Image.LANCZOS)
        if not (alpha_in and fr.getextrema()[3][0] < 20):
            fr.putalpha(alpha)                     # même détourage pour toutes les images de l'animation
        big = fr.resize((max(1, int(w * s)), max(1, int(h * s))), Image.LANCZOS)
        can = Image.new("RGBA", (C, C), (0, 0, 0, 0))
        can.paste(big, (int(round(C / 2 - cx * s)), int(round(C / 2 - cy * s))), big)
        return can.resize((size, size), Image.LANCZOS)
    frames, durs = [], []
    try:
        src_im = Image.open(src)
        n = getattr(src_im, "n_frames", 1)
        if n > 1:                                  # cadre animé (GIF, WebP ou PNG animé)
            step = max(1, n // 90)
            for i in range(0, n, step):
                src_im.seek(i)
                frames.append(place(src_im.copy(), 512))
                durs.append(int(src_im.info.get("duration", 80) or 80) * step)
    except Exception:
        frames = []
    if len(frames) > 1:
        frames[0].save(dst, "WEBP", save_all=True, append_images=frames[1:], duration=durs, loop=0, quality=80, method=4)
        return "image/webp"
    im.putalpha(alpha)
    can = place(im, 1024)
    try:
        can.save(dst, "WEBP", quality=86, method=5)
        return "image/webp"
    except Exception:
        can.save(dst, "PNG")
        return "image/png"


def shop_effect(src, dst):
    """effet de profil : l'animation est gardée (GIF, WebP, PNG animé), juste allégée si elle est très grande"""
    from PIL import Image
    im = Image.open(src)
    n = getattr(im, "n_frames", 1)
    ext = os.path.splitext(src)[1].lower()
    if os.path.getsize(src) <= 8 * 1024 * 1024 and max(im.size) <= 2000:
        shutil.copyfile(src, dst)
        return {".gif": "image/gif", ".png": "image/png", ".apng": "image/apng", ".webp": "image/webp"}.get(ext, "image/webp")
    k = min(1.0, 1400.0 / max(im.size))
    frames, durs = [], []
    step = max(1, n // 120)
    for i in range(0, n, step):
        try:
            im.seek(i)
        except Exception:
            break
        fr = im.convert("RGBA")
        if k < 1:
            fr = fr.resize((int(fr.width * k), int(fr.height * k)), Image.LANCZOS)
        frames.append(fr)
        durs.append(int(im.info.get("duration", 60) or 60) * step)
    if len(frames) > 1:
        frames[0].save(dst, "WEBP", save_all=True, append_images=frames[1:], duration=durs, loop=0, quality=78, method=4)
    else:
        frames[0].save(dst, "WEBP", quality=85)
    return "image/webp"


def shop_add(src, name, price, coll, desc="", kind="f"):
    os.makedirs(SHOP_DIR, exist_ok=True)
    iid = "%x" % int(time.time() * 1000)
    dst = os.path.join(SHOP_DIR, iid + ".img")
    mime = shop_effect(src, dst) if kind in ("p", "b") else shop_cutout(src, dst)     # bannière : image gardée telle quelle
    extra = {}
    if kind == "p":
        try:   # fond noir (pas de transparence, ex. image de Gemini) : le noir sera enlevé à l'affichage ; image fixe : animée par l'appli
            from PIL import Image
            im_ = Image.open(dst)
            has_a = im_.mode in ("RGBA", "LA") or "transparency" in im_.info
            if has_a:
                has_a = im_.convert("RGBA").getextrema()[3][0] < 200
            extra = {"bl": 0 if has_a else 1, "an": 1 if getattr(im_, "n_frames", 1) > 1 else 0}
        except Exception:
            extra = {"bl": 1, "an": 0}
    with _shop_lock:
        d = shop_load()
        d["items"].append({"id": iid, "n": name.strip()[:60] or "Cadre", "p": max(0, int(price)), "c": coll.strip()[:40] or "Collection",
                           "d": desc.strip()[:200], "m": mime, "t": int(time.time()), "k": kind, **extra})
        shop_save(d)
    return iid


def shop_edit(iid, **kw):
    with _shop_lock:
        d = shop_load()
        for it in d["items"]:
            if it["id"] == iid:
                it.update(kw)
        shop_save(d)


def shop_remove(iid):
    with _shop_lock:
        d = shop_load()
        d["items"] = [it for it in d["items"] if it["id"] != iid]
        shop_save(d)
    try:
        os.remove(os.path.join(SHOP_DIR, iid + ".img"))
    except Exception:
        pass


def shop_public(known="", urls=False):
    """Ce que les applis reçoivent : les cadres avec leur image (rien si elles ont déjà la bonne version).
    urls=True (FLIXORA Web et .exe) : un lien vers chaque image au lieu de l'image entière dans la réponse,
    sinon la réponse devient énorme quand il y a beaucoup de créations et le site n'arrive pas à la recevoir."""
    d = shop_load()
    if known and str(d["v"]) == str(known):
        return {"same": True, "v": d["v"]}
    if urls:
        return {"v": d["v"], "items": [{"id": it["id"], "n": it["n"], "p": it["p"], "c": it["c"], "d": it.get("d", ""), "k": it.get("k", "f"),
                                        "bl": it.get("bl", 0), "an": it.get("an", 1), "img": "/api/shopimg/%s?v=%s" % (it["id"], d["v"])}
                                       for it in d["items"] if os.path.isfile(os.path.join(SHOP_DIR, it["id"] + ".img"))]}
    if _shop_cache["v"] == d["v"]:
        return _shop_cache["data"]
    items = []
    for it in d["items"]:
        try:
            with open(os.path.join(SHOP_DIR, it["id"] + ".img"), "rb") as f:
                b = base64.b64encode(f.read()).decode()
            items.append({"id": it["id"], "n": it["n"], "p": it["p"], "c": it["c"], "d": it.get("d", ""), "k": it.get("k", "f"), "bl": it.get("bl", 0), "an": it.get("an", 1),
                          "img": "data:%s;base64,%s" % (it.get("m", "image/webp"), b)})
        except Exception:
            pass
    out = {"v": d["v"], "items": items}
    _shop_cache.update(v=d["v"], data=out)
    return out


def reviews_summary(me=""):
    """avis de tout le monde : {id: {"n": nombre, "s": score sur 100, "mine": note, "list": [...]}}"""
    out = {}
    with _REV_LOCK:
        for iid, people in _reviews().items():
            lst = sorted(people.items(), key=lambda kv: -kv[1].get("at", 0))
            if not lst:
                continue
            pts = [{1: 0, 2: 75, 3: 100}.get(v.get("r"), 50) for _, v in lst]
            out[iid] = {"n": len(lst), "s": int(round(sum(pts) / len(pts))),
                        "mine": (people.get(me) or {}).get("r", 0) if me else 0,
                        "list": [{"n": v.get("n", "?"), "r": v.get("r", 0), "t": v.get("t", ""), "at": int(v.get("at", 0)),
                                  "me": k == me} for k, v in lst[:50]]}
    return out


def review_put(iid, who, name, r, text):
    iid = re.sub(r"[^0-9A-Za-z_\-]", "", str(iid))[:40]
    if not iid or not who:
        return False
    with _REV_LOCK:
        db = _reviews()
        people = db.setdefault(iid, {})
        if not r and not text:
            people.pop(who, None)
            if not people:
                db.pop(iid, None)
        else:
            old = people.get(who) or {}
            people[who] = {"n": (name or old.get("n") or "Invité")[:40], "r": int(r) if r in (1, 2, 3) else old.get("r", 0),
                           "t": (text if text is not None else old.get("t", ""))[:600], "at": time.time()}
        try:
            tmp = REVIEWS_FILE + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(db, f, ensure_ascii=False)
            os.replace(tmp, REVIEWS_FILE)
        except Exception:
            return False
    return True


CURSOR_FILE = os.path.join(BASE, "flixora_curseur.png")


def cursor_style(cfg):
    """le curseur choisi par le propriétaire, pour FLIXORA Web et FLIXORA.exe (rien sur téléphone ni télé)"""
    v = cfg.get("cursor_v")
    if not v or not os.path.isfile(CURSOR_FILE):
        return ""
    sz = int(cfg.get("cursor_size") or 32)
    hx, hy = (sz // 2, sz // 2) if cfg.get("cursor_hot") == "c" else (1, 1)
    if cfg.get("cursor_hot") == "f" and cfg.get("cursor_hxy"):      # la pointe enregistrée dans le fichier .cur
        hx, hy = int(cfg["cursor_hxy"][0] * sz), int(cfg["cursor_hxy"][1] * sz)
    hx, hy = max(0, min(sz - 1, hx)), max(0, min(sz - 1, hy))
    u = "url('/cursor.png?v=%s') %d %d" % (v, hx, hy)
    # « :root » : passe devant le curseur FLIXORA de base
    return ("<style id='flx-cursor'>:root,:root body,:root *{cursor:%s,auto!important}"
            ":root a,:root button,:root [onclick],:root .tile,:root label,:root select{cursor:%s,pointer!important}"
            ":root input,:root textarea,:root [contenteditable]{cursor:%s,text!important}</style>" % (u, u, u))


def cursor_make(src, size):
    """met l'image choisie à la bonne taille pour un curseur (les navigateurs refusent les grands curseurs)"""
    ff = find_tool("ffmpeg")
    if not ff:
        return False
    tmp = CURSOR_FILE + ".tmp.png"
    inp = ["-i", src]
    hot = None
    try:
        with open(src, "rb") as f_:
            head = f_.read(22)
        # fichier curseur Windows (.cur) : on garde sa pointe et on le lit comme une icône
        if len(head) >= 22 and head[:4] in (b"\x00\x00\x02\x00", b"\x00\x00\x01\x00"):
            data = bytearray(open(src, "rb").read())
            w0 = data[6] or 256
            if data[2] == 2:
                hot = (int.from_bytes(data[10:12], "little") / w0, int.from_bytes(data[12:14], "little") / w0)
                data[2] = 1
                data[10:14] = b"\x01\x00\x20\x00"
            ico = CURSOR_FILE + ".src.ico"
            with open(ico, "wb") as f_:
                f_.write(data)
            inp = ["-f", "ico", "-i", ico]
    except Exception:
        pass
    try:
        subprocess.run([ff, "-y", "-v", "error"] + inp + ["-frames:v", "1", "-vf",
                        "scale=%d:%d:force_original_aspect_ratio=decrease:flags=lanczos,format=rgba" % (size, size), tmp],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30, creationflags=NO_WINDOW)
        if os.path.isfile(tmp) and os.path.getsize(tmp) > 50:
            os.replace(tmp, CURSOR_FILE)
            return hot or True
        return False
    except Exception:
        pass
    return False


def save_config(cfg):
    """écriture sûre : fichier temporaire puis remplacement d'un coup (jamais de fichier à moitié écrit),
    une écriture à la fois, et une copie de secours de la dernière version correcte"""
    with _CFG_LOCK:
        for _try in range(3):
            try:
                data = json.dumps(cfg, indent=2, ensure_ascii=False)
                break
            except RuntimeError:          # réglages modifiés pendant la copie par un autre fil : on recommence
                time.sleep(0.02)
        else:
            return
        tmp = CONFIG_FILE + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            if os.path.isfile(CONFIG_FILE):
                try:
                    shutil.copyfile(CONFIG_FILE, CONFIG_FILE + ".bak")
                except Exception:
                    pass
            os.replace(tmp, CONFIG_FILE)
        except Exception:
            try:
                os.remove(tmp)
            except Exception:
                pass


def prepare_folder(folder):
    os.makedirs(folder, exist_ok=True)


_TS_IP = {"at": 0.0, "ip": None, "busy": False}


def tailscale_ip():
    """adresse Tailscale du PC (100.x.x.x), gardée en mémoire : jamais d'attente.
    Elle est relue en fond toutes les minutes (le programme Tailscale peut mettre plusieurs secondes à répondre)."""
    if time.time() - _TS_IP["at"] > 60 and not _TS_IP["busy"]:
        _TS_IP["busy"] = True

        def _refresh():
            try:
                _TS_IP["ip"] = _tailscale_ip_now()
            finally:
                _TS_IP["at"] = time.time()
                _TS_IP["busy"] = False
        threading.Thread(target=_refresh, daemon=True).start()
    return _TS_IP["ip"]


def _tailscale_ip_now():
    ips = set()
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except Exception:
        pass
    exe = shutil.which("tailscale")
    if not exe and IS_WIN:
        cand = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe")
        exe = cand if os.path.isfile(cand) else None
    if exe:
        try:
            out = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=4,
                                 creationflags=NO_WINDOW).stdout
            ips.update(out.split())
        except Exception:
            pass
    for ip in sorted(ips):
        parts = ip.split(".")
        if len(parts) == 4 and parts[0] == "100" and 64 <= int(parts[1]) <= 127:
            return ip
    return None


def tailscale_installed():
    if shutil.which("tailscale"):
        return True
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    return os.path.isfile(os.path.join(pf, "Tailscale", "tailscale.exe"))


def install_tailscale(log):
    """installe Tailscale avec winget (Windows demande « Oui » une fois), puis ouvre sa connexion"""
    if not IS_WIN:
        return
    log("Installation de Tailscale… (accepte la fenêtre de Windows)")
    try:
        r = subprocess.run(["winget", "install", "--id", "Tailscale.Tailscale", "-e", "--silent",
                            "--accept-source-agreements", "--accept-package-agreements"],
                           capture_output=True, text=True, timeout=900, creationflags=NO_WINDOW)
        ok = tailscale_installed()
    except Exception as e:
        log("Installation de Tailscale impossible (%s). Utilise le bouton « Télécharger Tailscale »." % e)
        return
    if not ok:
        log("Tailscale ne s'est pas installé. Utilise le bouton « Télécharger Tailscale ».")
        return
    log("✓ Tailscale installé. Connecte-toi dans la fenêtre Tailscale (même compte que sur ton téléphone).")
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    gui = os.path.join(pf, "Tailscale", "tailscale-ipn.exe")
    try:
        if os.path.isfile(gui):
            subprocess.Popen([gui])
        subprocess.Popen([os.path.join(pf, "Tailscale", "tailscale.exe"), "login"], creationflags=NO_WINDOW)
    except Exception:
        pass


def wake_info():
    """adresse de la carte réseau câblée (pour rallumer le PC à distance) + adresse de diffusion du réseau"""
    mac = ""
    if IS_WIN:
        try:
            out = subprocess.run(["getmac", "/v", "/fo", "csv", "/nh"], capture_output=True, text=True,
                                 timeout=10, creationflags=NO_WINDOW).stdout
            rows = []
            for line in out.splitlines():
                cols = [c.strip('"') for c in line.split('","')]
                if len(cols) >= 3 and re.match(r"^([0-9A-F]{2}-){5}[0-9A-F]{2}$", cols[2].strip('"'), re.I):
                    rows.append((cols[0].lower() + " " + cols[1].lower(), cols[2].strip('"')))
            wired = [m for n, m in rows if "ethernet" in n or "realtek" in n or "intel(r) ethernet" in n or "gbe" in n]
            wifi = [m for n, m in rows if "wi-fi" in n or "wireless" in n or "wlan" in n]
            mac = (wired or [m for n, m in rows if (n, m) not in wifi] or [""])[0]
        except Exception:
            pass
    if not mac:
        import uuid
        n = uuid.getnode()
        mac = "-".join("%02X" % ((n >> s) & 0xFF) for s in range(40, -1, -8))
    ip = local_ip().split(".")
    bcast = ".".join(ip[:3] + ["255"]) if len(ip) == 4 else "255.255.255.255"
    return {"mac": mac.replace(":", "-").upper(), "bcast": bcast}


def prepare_wake():
    """active le réveil par le réseau dans Windows (demande « Oui » une fois)"""
    if not IS_WIN:
        return
    import base64
    script = r"""
Get-NetAdapter -Physical | Where-Object { $_.MediaType -match '802.3' } | ForEach-Object {
  Set-NetAdapterPowerManagement -Name $_.Name -WakeOnMagicPacket Enabled -ErrorAction SilentlyContinue
  foreach ($k in '*WakeOnMagicPacket','S5WakeOnLan','EnablePME') {
    Set-NetAdapterAdvancedProperty -Name $_.Name -RegistryKeyword $k -RegistryValue 1 -ErrorAction SilentlyContinue
  }
}
New-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -Value 0 -PropertyType DWord -Force | Out-Null
"""
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    outer = ("Start-Process powershell -Verb RunAs -WindowStyle Hidden "
             "-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand','%s'" % enc)
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", outer], creationflags=NO_WINDOW)
    except Exception:
        pass


_TS_DNS = {"at": 0, "name": None}


def tailscale_dns():
    """nom Tailscale du PC (ex. pc-de-mathe.tail1234.ts.net) : le téléphone le trouve même si l'adresse change.
    Lu en fond : jamais d'attente."""
    if time.time() - _TS_DNS["at"] < 300:
        return _TS_DNS["name"]
    _TS_DNS["at"] = time.time()
    threading.Thread(target=_tailscale_dns_now, daemon=True).start()
    return _TS_DNS["name"]


def _tailscale_dns_now():
    exe = shutil.which("tailscale")
    if not exe and IS_WIN:
        cand = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe")
        exe = cand if os.path.isfile(cand) else None
    name = None
    if exe:
        try:
            out = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=5,
                                 creationflags=NO_WINDOW).stdout
            name = (json.loads(out).get("Self") or {}).get("DNSName", "").rstrip(".") or None
        except Exception:
            name = None
    _TS_DNS["name"] = name
    return name


PUBLIC_PORT = PORT + 2      # porte réservée à Internet (Tailscale Funnel) : règles strictes, jamais « local »
PUBLIC_URL = ""             # https://….ts.net quand l'accès par Internet est activé


def tailscale_exe():
    exe = shutil.which("tailscale")
    if not exe and IS_WIN:
        cand = os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tailscale", "tailscale.exe")
        exe = cand if os.path.isfile(cand) else None
    return exe


def funnel_start(log=None):
    """ouvre FLIXORA sur Internet avec Tailscale Funnel : adresse https fixe, sans Tailscale chez les invités.
    Renvoie (adresse, lien à ouvrir pour autoriser Funnel la 1re fois)."""
    global PUBLIC_URL
    exe = tailscale_exe()
    if not exe:
        return "", ""
    try:
        r = subprocess.run([exe, "funnel", "--bg", "--yes", "http://127.0.0.1:%d" % PUBLIC_PORT],
                           capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW)
        out = (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired as e:
        out = ((e.stdout or b"") if isinstance(e.stdout, bytes) else (e.stdout or "").encode()).decode("utf-8", "ignore")
    except Exception as e:
        out = str(e)
    m = re.search(r"https://login\.tailscale\.com/\S+", out)
    if m and "funnel" in out.lower() and "enable" in out.lower():
        return "", m.group(0)
    url = funnel_url()
    if url:
        PUBLIC_URL = url
        CF["funnel"] = url
    elif log:
        log("Accès par Internet : %s" % out.strip()[:160])
    return url, (m.group(0) if m else "")


def funnel_url():
    """adresse https de FLIXORA sur Internet si Funnel est actif vers la porte Internet"""
    exe = tailscale_exe()
    if not exe:
        return ""
    try:
        st = json.loads(subprocess.run([exe, "funnel", "status", "--json"], capture_output=True, text=True,
                                       timeout=8, creationflags=NO_WINDOW).stdout or "{}")
        on = any(v for v in (st.get("AllowFunnel") or {}).values())
        if on and str(PUBLIC_PORT) in json.dumps(st.get("Web") or {}):
            for hp in (st.get("AllowFunnel") or {}):
                host = hp.split(":")[0]
                if host:
                    return "https://" + host
    except Exception:
        pass
    return ""


def funnel_stop():
    global PUBLIC_URL
    exe = tailscale_exe()
    if exe:
        try:
            subprocess.run([exe, "funnel", "--https=443", "off"], capture_output=True, timeout=15, creationflags=NO_WINDOW)
        except Exception:
            pass
    PUBLIC_URL = ""


# ---- accès par Internet SANS Tailscale : tunnel Cloudflare gratuit, sans compte ----------------------------
# Le PC télécharge cloudflared tout seul et ouvre une adresse https://….trycloudflare.com vers la porte Internet.
# L'adresse change à chaque démarrage : elle est envoyée au bot Discord, et les applis la lui redemandent.
CF = {"proc": None, "url": "", "on": False, "funnel": ""}


def cloudflared_exe(log=None):
    p = shutil.which("cloudflared") or os.path.join(BASE, "cloudflared.exe" if IS_WIN else "cloudflared")
    if os.path.isfile(p):
        return p
    if IS_WIN:
        name = "cloudflared-windows-amd64.exe"
    else:   # serveur en ligne (Oracle Cloud = processeur ARM) ou Linux classique
        import platform
        name = "cloudflared-linux-arm64" if platform.machine().lower() in ("aarch64", "arm64") else "cloudflared-linux-amd64"
    try:
        if log:
            log("Accès par Internet : téléchargement de Cloudflare (une seule fois)…")
        tmp = p + ".part"
        req = urllib.request.Request("https://github.com/cloudflare/cloudflared/releases/latest/download/" + name,
                                     headers={"User-Agent": "FLIXORA"})
        with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
            shutil.copyfileobj(r, f)
        os.replace(tmp, p)
        if not IS_WIN:
            os.chmod(p, 0o755)
        return p
    except Exception as e:
        if log:
            log("Accès par Internet : Cloudflare pas téléchargé (%s)" % str(e)[:80])
        return None


def cf_start(log=None, on_url=None):
    """lance le tunnel et le relance tout seul s'il s'arrête (coupure Internet, mise en veille…)"""
    if CF["on"]:
        return
    CF["on"] = True

    def run():
        global PUBLIC_URL
        wait = 5
        proto = "http2"          # passe par le port 443 normal (QUIC/UDP est souvent bloqué par les box)
        while CF["on"]:
            exe = cloudflared_exe(log)
            if not exe:
                time.sleep(300)
                continue
            try:
                pr = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--protocol", proto,
                                       "--url", "http://127.0.0.1:%d" % PUBLIC_PORT],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="ignore",
                                      creationflags=NO_WINDOW)
                CF["proc"] = pr
                pending, t0 = "", time.time()

                def _watch(p=pr):           # adresse donnée mais tunnel jamais branché : on relance
                    time.sleep(45)
                    if CF["proc"] is p and not CF["url"] and p.poll() is None:
                        if log:
                            log("Accès par Internet : Cloudflare ne se branche pas, nouvel essai…")
                        p.terminate()
                threading.Thread(target=_watch, daemon=True).start()
                for line in pr.stdout:
                    m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", line)
                    if m:
                        pending = m.group(0)    # pas encore utilisable : on attend que le tunnel soit branché
                    if log and re.search(r"\b(ERR|WRN)\b", line) and not re.search(r"(?i)cert\.pem|origincert|update|stream closed|context canceled|failed to serve incoming request|connection reset|broken pipe|client disconnected|control stream", line):
                        k = re.sub(r"^\S+\s+", "", line.strip())[:140]
                        if k != CF.get("lasterr"):    # erreurs de Cloudflare dans le journal (sans répéter la même)
                            CF["lasterr"] = k
                            log("Cloudflare : " + k)
                    if pending and pending != CF["url"] and re.search(r"(?i)registered tunnel connection", line):
                        CF["url"] = PUBLIC_URL = pending
                        wait = 5
                        if log:
                            log("✓ Accès par Internet actif (sans Tailscale) : " + PUBLIC_URL)
                        if on_url:
                            try:
                                on_url(PUBLIC_URL)
                            except Exception:
                                pass
                        threading.Thread(target=_cf_health, args=(pr, pending, log), daemon=True).start()
                pr.wait()
                if log and CF["on"]:
                    log("Accès par Internet : le tunnel Cloudflare s'est arrêté (code %s), il redémarre…" % pr.returncode)
            except Exception as e:
                if log:
                    log("Accès par Internet : %s" % str(e)[:80])
            if CF["url"] and PUBLIC_URL == CF["url"]:
                PUBLIC_URL = ""
            CF["url"] = ""
            if CF["on"]:
                time.sleep(wait)
                wait = min(wait * 2, 120)
    threading.Thread(target=run, daemon=True).start()


def _cf_health(proc, url, log=None):
    """vérifie toutes les minutes que l'adresse Cloudflare marche vraiment depuis Internet.
    Cloudflare peut couper une adresse « trycloudflare » sans arrêter le programme : on la remplace alors tout seul."""
    def get(u):
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "FLIXORA"})
            with urllib.request.urlopen(req, timeout=12) as r:
                return r.read(400).decode("utf-8", "replace")
        except Exception:
            return None
    time.sleep(75)                     # le temps que l'adresse soit connue partout
    fails = 0
    while CF["on"] and CF["proc"] is proc and proc.poll() is None and CF["url"] == url:
        body = get(url + "/api/ping")
        if body and APP_NAME in body:
            fails = 0
        elif get("https://www.cloudflare.com/cdn-cgi/trace"):     # Internet marche, mais pas notre adresse
            fails += 1
            if fails >= 3:
                hist = [t for t in CF.get("hrest", []) if time.time() - t < 3600]
                if len(hist) >= 5:             # trop de remplacements en 1 h : sûrement autre chose (DNS du PC…)
                    if log and not CF.get("hwarn"):
                        CF["hwarn"] = True
                        log("Accès par Internet : l'adresse Cloudflare ne répond pas depuis ce PC, mais je n'insiste plus (vérifie ta box ou ton antivirus).")
                    return
                CF["hrest"] = hist + [time.time()]
                if log:
                    log("Accès par Internet : l'adresse Cloudflare ne répond plus, je la remplace par une nouvelle…")
                try:
                    proc.terminate()       # la boucle de cf_start relance le tunnel et prévient le site et le bot
                except Exception:
                    pass
                return
        time.sleep(60)


def cf_stop():
    global PUBLIC_URL
    CF["on"] = False
    try:
        if CF["proc"]:
            CF["proc"].terminate()
    except Exception:
        pass
    if PUBLIC_URL and PUBLIC_URL == CF["url"]:
        PUBLIC_URL = ""
    CF["url"] = ""


MAIL_RE = re.compile(r"^[a-z0-9](?:[a-z0-9._%+-]{0,62}[a-z0-9])?@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,24}$")
MAIL_TYPOS = {"gmial.com": "gmail.com", "gmai.com": "gmail.com", "gmail.fr": "gmail.com", "gmal.com": "gmail.com", "gamil.com": "gmail.com",
              "hotmial.com": "hotmail.com", "hotmai.com": "hotmail.com", "hotmail.con": "hotmail.com", "outlok.com": "outlook.com",
              "yahooo.com": "yahoo.com", "yaho.com": "yahoo.com", "icloud.fr": "icloud.com", "gmail.con": "gmail.com"}
MAIL_TRASH = {"yopmail.com", "yopmail.fr", "mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com", "temp-mail.org",
              "trashmail.com", "jetable.org", "throwawaymail.com", "getnada.com", "sharklasers.com", "maildrop.cc", "dispostable.com"}


def mail_check(email):
    """adresse e-mail valable : bonne forme, pas une adresse jetable, et le domaine existe vraiment sur Internet"""
    e = (email or "").strip().lower()
    if len(e) > 120 or ".." in e or not MAIL_RE.match(e):
        return None, "Cette adresse e-mail n'est pas valable (exemple : prenom@gmail.com)."
    dom = e.split("@", 1)[1]
    if dom in MAIL_TYPOS:
        return None, "Tu voulais sûrement écrire @%s ?" % MAIL_TYPOS[dom]
    if dom in MAIL_TRASH:
        return None, "Les adresses e-mail jetables ne sont pas acceptées."
    try:
        old = socket.getdefaulttimeout()
        socket.setdefaulttimeout(4)
        try:
            socket.getaddrinfo(dom, None)
        finally:
            socket.setdefaulttimeout(old)
    except socket.gaierror:
        try:                                    # le PC a-t-il Internet ? (sinon on ne bloque pas pour ça)
            socket.getaddrinfo("gmail.com", None)
            return None, "Le site de cette adresse (%s) n'existe pas. Vérifie ton e-mail." % dom
        except Exception:
            pass
    except Exception:
        pass
    return e, ""


def pass_check(pw, email=""):
    """mot de passe valable : 8 caractères ou plus, au moins une lettre et un chiffre, pas trop facile"""
    pw = pw or ""
    if len(pw) < 8:
        return "Mot de passe trop court : au moins 8 caractères."
    if len(pw) > 128:
        return "Mot de passe trop long."
    if not re.search(r"[A-Za-z]", pw) or not re.search(r"[0-9]", pw):
        return "Le mot de passe doit avoir au moins une lettre et un chiffre."
    low = pw.lower()
    if low in ("password1", "motdepasse1", "azerty123", "qwerty123", "12345678a", "abc12345", "flixora1", "flixora123") or len(set(low)) < 4:
        return "Ce mot de passe est trop facile à deviner."
    if email and email.split("@")[0].lower() in low and len(email.split("@")[0]) >= 4:
        return "Le mot de passe ne doit pas contenir ton adresse e-mail."
    return ""


def mail_id(email):
    """même numéro de compte que l'appli Android pour la même adresse"""
    h = hashlib.sha256(("flixora-mail:" + email).encode("utf-8")).hexdigest()
    out = "9"
    i = 0
    while len(out) < 18:
        out += str(int(h[i], 16) % 10)
        i += 1
    return out


def all_hosts():
    """toutes les adresses où le téléphone peut joindre le PC (Wi-Fi, puis à distance)"""
    hosts = ["%s:%d" % (local_ip(), PORT)]
    ts = tailscale_ip()
    if ts:
        hosts.append("%s:%d" % (ts, PORT))
    dns = tailscale_dns()
    if dns:
        hosts.append("%s:%d" % (dns, PORT))
    if PUBLIC_URL:
        hosts.append(PUBLIC_URL)          # par Internet : marche de partout, sans Tailscale
    if CF.get("funnel") and CF["funnel"] not in hosts:
        hosts.append(CF["funnel"])        # Tailscale Funnel en secours si Cloudflare ne répond pas
    return hosts


FW_RULE = "FLIXORA PC (Tailscale)"


def ensure_remote_firewall(cfg, log):
    """Windows bloque souvent les connexions qui arrivent par Tailscale (réseau « public ») :
    on autorise le port de FLIXORA seulement pour tes appareils Tailscale (100.64.0.0/10).
    Windows demande « Oui » une seule fois."""
    import base64
    if not IS_WIN or not tailscale_installed():
        return
    try:
        r = subprocess.run(["netsh", "advfirewall", "firewall", "show", "rule", "name=" + FW_RULE],
                           capture_output=True, text=True, timeout=8, creationflags=NO_WINDOW)
        if r.returncode == 0 and "8787" in r.stdout:
            if not cfg.get("fw_ts_ok"):
                cfg["fw_ts_ok"] = True
                save_config(cfg)
                log("✓ Ton téléphone peut joindre ce PC de loin (Tailscale)")
            return
    except Exception:
        return
    if time.time() - cfg.get("fw_asked_at", 0) < 20 * 3600:
        return
    cfg["fw_asked_at"] = time.time()
    save_config(cfg)
    log("Autorisation pour regarder de loin : clique « Oui » dans la fenêtre de Windows")
    script = (
        "New-NetFirewallRule -DisplayName '%s' -Name 'FLIXORA-TS' -Direction Inbound -Action Allow -Protocol TCP "
        "-LocalPort %d -RemoteAddress 100.64.0.0/10 -Profile Any -ErrorAction SilentlyContinue | Out-Null\n"
        # les anciennes règles « bloquer » créées par Windows pour Python sur les réseaux publics
        "Get-NetFirewallRule -Direction Inbound -Action Block -ErrorAction SilentlyContinue | Where-Object {\n"
        "  ($_ | Get-NetFirewallApplicationFilter).Program -match 'python' } | Remove-NetFirewallRule -ErrorAction SilentlyContinue\n"
    ) % (FW_RULE, PORT)
    enc = base64.b64encode(script.encode("utf-16-le")).decode()
    outer = ("Start-Process powershell -Verb RunAs -WindowStyle Hidden "
             "-ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-EncodedCommand','%s'" % enc)
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-WindowStyle", "Hidden", "-Command", outer], creationflags=NO_WINDOW)
    except Exception:
        pass


def safe_name(text):
    """nom de fichier ou de dossier sans caractères interdits par Windows"""
    text = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", text or "").strip().strip(".")
    return re.sub(r"\s+", " ", text)[:150]


def human_size(b):
    if b >= 1024 ** 3:
        return ("%.1f Go" % (b / 1024 ** 3)).replace(".", ",")
    return "%d Mo" % max(1, b // (1024 ** 2))


def local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


# ----------------------------------------------------------------- ffmpeg
def find_tool(name):
    p = shutil.which(name)
    if p:
        return p
    cands = []
    la = os.environ.get("LOCALAPPDATA", "")
    if la:
        cands.append(os.path.join(la, "Microsoft", "WinGet", "Links", name + ".exe"))
        pk = os.path.join(la, "Microsoft", "WinGet", "Packages")
        if os.path.isdir(pk):
            for d in os.listdir(pk):
                if "ffmpeg" in d.lower():
                    for r, _ds, fs in os.walk(os.path.join(pk, d)):
                        if name + ".exe" in fs:
                            cands.append(os.path.join(r, name + ".exe"))
    cands += [r"C:\ffmpeg\bin\%s.exe" % name, os.path.join(BASE, name + ".exe")]
    for c in cands:
        if os.path.isfile(c):
            return c
    return None


def image_size(path):
    """(largeur, hauteur) d'une image JPEG / PNG / WEBP sans bibliothèque, ou None"""
    try:
        with open(path, "rb") as f:
            head = f.read(64 * 1024)
        if head[:8] == b"\x89PNG\r\n\x1a\n":
            return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")
        if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
            if head[12:16] == b"VP8 ":
                return int.from_bytes(head[26:28], "little") & 0x3fff, int.from_bytes(head[28:30], "little") & 0x3fff
            if head[12:16] == b"VP8X":
                return 1 + int.from_bytes(head[24:27], "little"), 1 + int.from_bytes(head[27:30], "little")
        if head[:2] == b"\xff\xd8":
            i = 2
            while i < len(head) - 9:
                if head[i] != 0xFF:
                    i += 1
                    continue
                m = head[i + 1]
                if m in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF):
                    return int.from_bytes(head[i + 7:i + 9], "big"), int.from_bytes(head[i + 5:i + 7], "big")
                i += 2 + int.from_bytes(head[i + 2:i + 4], "big")
    except Exception:
        pass
    return None


# ----------------------------------------------------------------- noms
JUNK = re.compile(
    r"[\s\-\[\(]*\b(2160p|1080p|720p|480p|4k|uhd|x264|x265|h\.?264|h\.?265|hevc|web-?dl|webrip|"
    r"bluray|blu-ray|brrip|bdrip|hdrip|dvdrip|hdtv|multi|french|truefrench|vostfr|vff|vfq|vf|"
    r"aac|ac3|dts|hdr|10bit|subfrench)\b.*$",
    re.I,
)
SXE = re.compile(r"[Ss](\d{1,2})[\s._-]*[Ee](\d{1,3})")
XE = re.compile(r"\b(\d{1,2})x(\d{1,3})\b")
EP = re.compile(r"(?:^|[\s._-])(?:e|ep|episode|épisode)[\s._-]*(\d{1,3})", re.I)
LEAD = re.compile(r"^(\d{1,3})(?:[\s._-]|$)")
SEASON = re.compile(r"(?:saison|season|s)[\s._-]*(\d{1,2})", re.I)
YEAR = re.compile(r"[\s(\[._-]((?:19|20)\d{2})(?:[\s)\]._-]|$)")


def tidy(text):
    # « 401_Unauthorized.mkv (1) » -> « Unauthorized »
    text = re.sub(r"\s*\(\d+\)\s*$", "", text)
    text = re.sub(r"[ ._-]*\b(mkv|mp4|avi|m4v|mov|webm)\s*$", "", text, flags=re.I)
    text = text.replace("_", " ").replace(".", " ")
    text = re.sub(r"\s+", " ", text).strip(" -_[]()")
    return text


# étiquettes ajoutées par les copies améliorées : « (1080p 60 ips) », « (HD) »…
COPY_TAG = re.compile(r"\s*\((?:HD|FLIXORA|MP4|\d{3,4}p(?:\s*60\s*ips)?|60\s*ips)\)\s*$", re.I)


def send_to_trash(path):
    """met un fichier dans la Corbeille de Windows (on peut le restaurer)"""
    if not IS_WIN:
        try:
            os.remove(path)
            return True
        except OSError:
            return False
    try:
        import ctypes
        from ctypes import wintypes

        class SHFILEOPSTRUCTW(ctypes.Structure):
            _fields_ = [("hwnd", wintypes.HWND), ("wFunc", ctypes.c_uint), ("pFrom", wintypes.LPCWSTR),
                        ("pTo", wintypes.LPCWSTR), ("fFlags", ctypes.c_ushort), ("fAnyOperationsAborted", wintypes.BOOL),
                        ("hNameMappings", ctypes.c_void_p), ("lpszProgressTitle", wintypes.LPCWSTR)]
        op = SHFILEOPSTRUCTW()
        op.wFunc = 3                                     # FO_DELETE
        op.pFrom = os.path.abspath(path) + "\0"
        op.fFlags = 0x0040 | 0x0010 | 0x0400 | 0x0004    # Corbeille, sans question, sans erreur, sans fenêtre
        return ctypes.windll.shell32.SHFileOperationW(ctypes.byref(op)) == 0 and not os.path.exists(path)
    except Exception:
        return False


SMALL_WORDS = {"de", "du", "des", "la", "le", "les", "et", "à", "a", "au", "aux", "en", "of", "the", "and", "in", "on", "d", "l"}


def nice_case(t):
    """« cobra kai » -> « Cobra Kai », « les goonies » -> « Les Goonies » (seulement si tout est en minuscules)"""
    if not t or t != t.lower() or not re.search(r"[a-zà-ÿ]", t):
        return t
    words = t.split(" ")
    out = []
    for i, w in enumerate(words):
        if i > 0 and w in SMALL_WORDS:
            out.append(w)
        else:
            out.append(w[:1].upper() + w[1:])
    return " ".join(out)


def clean_title(stem):
    stem = COPY_TAG.sub("", stem) or stem
    t = stem.replace("_", " ").replace(".", " ")
    year = ""
    m = YEAR.search(" " + t + " ")
    if m:
        year = m.group(1)
        t = (" " + t + " ")[: m.start()]
    t = JUNK.sub("", t)
    t = nice_case(tidy(t))
    return (t or stem), year


def parse_episode(stem, index):
    """retourne (saison ou None, épisode, titre)"""
    m = SXE.search(stem) or XE.search(stem)
    if m:
        season, ep = int(m.group(1)), int(m.group(2))
        rest = tidy(stem[m.end():])
        rest = JUNK.sub("", rest)
        # numéro d'épisode répété au début (« 401 Unauthorized ») : on l'enlève
        rest = re.sub(r"^0*%d%02d\s+" % (season, ep), "", rest.strip())
        title = tidy(rest)
        return season, ep, title
    m = EP.search(stem)
    if m:
        ep = int(m.group(1))
        title = tidy(JUNK.sub("", stem[m.end():].replace("_", " ").replace(".", " ")))
        return None, ep, title
    m = LEAD.match(stem)
    if m:
        ep = int(m.group(1))
        title = tidy(JUNK.sub("", stem[m.end():].replace("_", " ").replace(".", " ")))
        return None, ep, title
    return None, index, tidy(JUNK.sub("", stem.replace("_", " ").replace(".", " ")))


def season_number(name, default=1):
    m = SEASON.search(name)
    if m:
        return int(m.group(1))
    m = re.search(r"\d{1,2}", name)
    return int(m.group(0)) if m else default


def natural_key(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def make_id(prefix, rel):
    return prefix + hashlib.sha1(rel.replace("\\", "/").lower().encode("utf-8")).hexdigest()[:16]


def is_video(name):
    return os.path.splitext(name)[1].lower() in VIDEO_EXT and not name.startswith(".")


def is_audio(name):
    return os.path.splitext(name)[1].lower() in AUDIO_EXT and not name.startswith(".")


def find_image_for_file(path):
    stem = os.path.splitext(path)[0]
    for ext in IMG_EXT:
        for cand in (stem + ext, stem + ext.upper()):
            if os.path.isfile(cand):
                return cand
    return None


def find_image_in_folder(folder):
    try:
        files = os.listdir(folder)
    except Exception:
        return None
    imgs = [f for f in files if os.path.splitext(f)[1].lower() in IMG_EXT]
    for name in POSTER_NAMES:
        for f in imgs:
            if os.path.splitext(f)[0].lower() == name:
                return os.path.join(folder, f)
    if imgs:
        # n'importe quel nom (« 1.jpg »…) : la plus récente posée dans le dossier = l'affiche
        return max((os.path.join(folder, f) for f in imgs), key=lambda x: os.path.getmtime(x) if os.path.exists(x) else 0)
    return None


# ----------------------------------------------------------------- affiches sur internet
import difflib
import unicodedata
import urllib.request
import urllib.error


def norm(text):
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\((film|serie|série|serie televisee|série télévisée|tv series|\d{4})[^)]*\)", " ", text)
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def similar(a, b):
    a, b = norm(a), norm(b)
    strip = lambda t: re.sub(r"^(the|les|le|la|l) ", "", t)
    if a and b and strip(a) == strip(b):
        return 1
    if not a or not b:
        return 0
    if a == b:
        return 1
    return difflib.SequenceMatcher(None, a, b).ratio()


class OnlinePosters:
    """
    Cherche toute seule l'affiche d'un film ou d'une série sur internet
    (iTunes, TVmaze, Wikipédia), et pour les séries l'image et le nom de chaque épisode.
    Tout est gardé dans le dossier caché, donc une seule recherche par titre.
    """
    RETRY = 6 * 3600     # titre pas trouvé : on réessaie 6 h plus tard
    RETRY_NET = 10 * 60  # problème d'internet : on réessaie 10 min plus tard

    def __init__(self, cache_dir_fn, on_found=None, on_log=None):
        self.cache_dir_fn = cache_dir_fn
        self.on_found = on_found
        self.on_log = on_log
        self.lock = threading.Lock()
        self.q = queue.Queue()
        self.pending = set()
        self.index = None
        self.enabled = True
        self.done = 0           # nombre de recherches terminées
        threading.Thread(target=self._worker, daemon=True).start()

    # ---- index
    def _dir(self):
        d = os.path.join(self.cache_dir_fn(), "affiches")
        os.makedirs(d, exist_ok=True)
        return d

    def _index_path(self):
        return os.path.join(self.cache_dir_fn(), "affiches.json")

    def _load(self):
        if self.index is None:
            try:
                with open(self._index_path(), "r", encoding="utf-8") as f:
                    self.index = json.load(f)
            except Exception:
                self.index = {}
        return self.index

    def _save(self):
        try:
            tmp = self._index_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.index, f, ensure_ascii=False)
            os.replace(tmp, self._index_path())
        except Exception:
            pass

    @staticmethod
    def key(kind, title, year):
        return "%s|%s|%s" % (kind, norm(title), year or "")

    # ---- appelé pendant la lecture du dossier (ne bloque jamais)
    def poster(self, kind, title, year):
        """chemin de l'affiche si déjà trouvée, sinon lance la recherche et renvoie None"""
        if not self.enabled or not norm(title):
            return None
        k = self.key(kind, title, year)
        with self.lock:
            e = self._load().get(k)
        if e and e.get("file"):
            if "trailer" not in e:
                self._ask(("trailer", kind, title, year))
            if "info" not in e:
                self._ask(("info", kind, title, year))
            if not e.get("hd"):
                self._ask(("hd", kind, title, year))
            p = os.path.join(self._dir(), e["file"])
            if os.path.isfile(p):
                return p
        wait = self.RETRY_NET if (e or {}).get("net") else self.RETRY
        if not e or (not e.get("file") and time.time() - e.get("t", 0) > wait):
            self._ask(("poster", kind, title, year))
        return None

    def episode(self, title, year, season, number):
        """(chemin image, vrai nom) d'un épisode si connus"""
        k = self.key("serie", title, year)
        with self.lock:
            e = self._load().get(k)
        if not e:
            return None, None
        ep = (e.get("eps") or {}).get("%d-%d" % (season, number))
        if not ep:
            return None, None
        path = None
        if ep.get("url"):
            fname = "%s_e%d_%d.jpg" % (hashlib.sha1(k.encode()).hexdigest()[:12], season, number)
            p = os.path.join(self._dir(), fname)
            if os.path.isfile(p) and os.path.getsize(p) > 0:
                path = p
            else:
                self._ask(("episode", ep["url"], p, title))
        return path, ep.get("name")

    def episode_more(self, title, year, season, number):
        """résumé et durée d'un épisode, si connus"""
        with self.lock:
            e = self._load().get(self.key("serie", title, year)) or {}
        return (e.get("eps") or {}).get("%d-%d" % (season, number)) or {}

    def _ask(self, job):
        jk = repr(job)
        with self.lock:
            if jk in self.pending:
                return
            self.pending.add(jk)
        self.q.put((jk, job))

    # ---- travail en arrière-plan
    def _worker(self):
        while True:
            jk, job = self.q.get()
            try:
                if job[0] == "poster":
                    self._find(*job[1:])
                elif job[0] == "trailer":
                    self._fill_trailer(*job[1:])
                elif job[0] == "meta":
                    self._fill_meta(*job[1:])
                elif job[0] == "info":
                    self._fill_info(*job[1:])
                elif job[0] == "hd":
                    self._upgrade_hd(*job[1:])
                else:
                    self._download(job[1], job[2])
            except Exception:
                pass
            with self.lock:
                self.pending.discard(jk)
                self.done += 1

    @staticmethod
    def _get(url, timeout=10):
        import ssl
        req = urllib.request.Request(url, headers={"User-Agent": "FLIXORA/1.0 (math_0235)"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.URLError as e:
            if not isinstance(getattr(e, "reason", None), ssl.SSLError):
                raise
        # certains PC (antivirus, Python sans certificats) bloquent la vérification HTTPS :
        # on réessaie avec les certificats de Windows, puis sans vérification
        # (ce ne sont que des affiches publiques, rien de personnel n'est envoyé)
        ctx = ssl.create_default_context()
        try:
            ctx.load_default_certs()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.read()
        except Exception:
            ctx = ssl._create_unverified_context()
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return r.read()

    _last_apple = 0.0

    def _json(self, url):
        # Apple n'accepte qu'environ 20 recherches par minute : on espace et on réessaie
        if "itunes.apple.com" in url:
            for attempt in range(3):
                wait = 3.2 - (time.time() - OnlinePosters._last_apple)
                if wait > 0:
                    time.sleep(wait)
                OnlinePosters._last_apple = time.time()
                try:
                    return json.loads(self._get(url).decode("utf-8"))
                except urllib.error.HTTPError as e:
                    if e.code not in (403, 429, 503) or attempt == 2:
                        raise
                    time.sleep(20 * (attempt + 1))
        return json.loads(self._get(url).decode("utf-8"))

    def _download(self, url, dest):
        data = self._get(url, 20)
        if len(data) < 500:
            raise ValueError("image vide")
        tmp = dest + ".tmp"
        with open(tmp, "wb") as f:
            f.write(data)
        os.replace(tmp, dest)

    def _find(self, kind, title, year):
        k = self.key(kind, title, year)
        found = None   # (url, eps)
        errors = []
        searches = [self._tvmaze, self._itunes_tv, self._wikipedia, self._wikipedia_en] if kind == "serie" \
            else [self._itunes_movie, self._itunes_movie_us, self._wikipedia, self._wikipedia_en]
        for fn in searches:
            try:
                found = fn(title, year, kind)
            except Exception as ex:
                errors.append(ex)
                found = None
            if found and found[0]:
                break
        entry = {"t": time.time(), "file": "", "hd": 1}
        if found and found[0]:
            fname = hashlib.sha1(k.encode()).hexdigest()[:16] + ".jpg"
            try:
                self._download(found[0], os.path.join(self._dir(), fname))
                entry["file"] = fname
            except Exception as ex:
                errors.append(ex)
            if found[1]:
                entry["eps"] = found[1]
        try:
            entry["trailer"] = self._find_trailer(kind, title, year)
        except Exception:
            pass
        try:
            entry["info"] = self._find_info(kind, title, year)
        except Exception:
            pass
        net_problem = not entry["file"] and len(errors) >= len(searches)
        if net_problem:
            entry["net"] = True
        with self.lock:
            self._load()[k] = entry
            self._save()
        if entry.get("trailer") and self.on_log:
            self.on_log("Bande-annonce trouvée : " + title)
        if entry["file"]:
            if self.on_found:
                self.on_found(title)
        # affiche pas trouvée sur internet : rien dans le Journal (tu mets tes images toi-même)

    def _upgrade_hd(self, kind, title, year):
        """les anciennes affiches (petites) sont retéléchargées en grand, une seule fois"""
        k = self.key(kind, title, year)
        with self.lock:
            e = self._load().get(k)
        if not e or not e.get("file") or e.get("hd"):
            return
        searches = [self._tvmaze, self._itunes_tv] if kind == "serie" else [self._itunes_movie, self._itunes_movie_us]
        url = None
        for fn in searches:
            try:
                f = fn(title, year, kind)
            except Exception:
                f = None
            if f and f[0]:
                url = f[0]
                break
        if url:
            try:
                self._download(url, os.path.join(self._dir(), e["file"]))
            except Exception:
                return
        with self.lock:
            self._load()[k]["hd"] = 1
            self._save()
        if url and self.on_found:
            self.on_found(title)

    def forget_misses(self):
        """« Relire » : on réessaie tout de suite les titres pas trouvés"""
        with self.lock:
            idx = self._load()
            for k in [k for k, v in idx.items() if not v.get("file")]:
                del idx[k]
            self._save()

    # ---- sources
    @staticmethod
    def _big_artwork(url):
        return re.sub(r"/\d+x\d+bb\.(jpg|png)$", "/2000x3000bb.jpg", url or "")

    def _itunes_movie(self, title, year, kind, country="FR", lang="fr_fr"):
        best = self._itunes_movie_best(title, year, country, lang)
        if best:
            return self._big_artwork(best.get("artworkUrl100")), None
        return None

    def _itunes_movie_best(self, title, year, country="FR", lang="fr_fr"):
        url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
            {"term": title, "media": "movie", "entity": "movie", "limit": 10, "country": country, "lang": lang})
        best, score = None, 0
        tw = norm(title).split()
        roman = {"ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}
        seq = int(tw[-1]) if len(tw) > 1 and tw[-1].isdigit() and int(tw[-1]) <= 12 else (roman.get(tw[-1], 0) if len(tw) > 1 else 0)
        for r in self._json(url).get("results", []):
            nw = norm(r.get("trackName", "")).split()
            nums = set(int(w) for w in nw if w.isdigit() and int(w) <= 12) | set(roman[w] for i, w in enumerate(nw) if i and w in roman)
            if seq and seq not in nums:
                continue                              # « Spider-Man 3 » : pas un autre Spider-Man
            if not seq and any(2 <= x <= 9 for x in nums):
                continue
            extra = [w for w in nw if w not in tw and len(w) > 2 and not w.isdigit() and w not in roman
                     and w not in ("the", "les", "des", "film", "movie", "version", "edition", "director", "cut")]
            if len(extra) >= 2:
                continue                              # « Spider-Man : Across the Spider-Verse » n'est pas « Spider-Man »
            s = max(similar(title, r.get("trackName", "")), similar(title, r.get("trackCensoredName", "")))
            ry = (r.get("releaseDate") or "")[:4]
            if year and ry == year:
                s += 0.3
            elif year and ry and abs(int(ry) - int(year)) > 1:
                s -= 0.4
            if s > score:
                best, score = r, s
        return best if best and score >= 0.75 else None

    def _find_trailer(self, kind, title, year):
        """lien de la bande-annonce (vidéo Apple), ou "" """
        # seulement la boutique française : bandes-annonces en français
        if kind == "film":
            for country, lang in (("FR", "fr_fr"),):
                try:
                    best = self._itunes_movie_best(title, year, country, lang)
                except Exception:
                    best = None
                if best and best.get("previewUrl"):
                    return best["previewUrl"]
            return ""
        for country, lang in (("FR", "fr_fr"),):
            try:
                url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
                    {"term": title, "media": "tvShow", "entity": "tvEpisode", "limit": 25,
                     "country": country, "lang": lang})
                for r in self._json(url).get("results", []):
                    show = re.sub(r",?\s*(saison|season)\s*\d+.*$", "", r.get("collectionName", ""), flags=re.I)
                    if r.get("previewUrl") and (similar(title, r.get("artistName", "")) >= 0.85
                                                or similar(title, show) >= 0.85):
                        return r["previewUrl"]
            except Exception:
                pass
        return ""

    GENRES_FR = {"drama": "Drame", "comedy": "Comédie", "action": "Action", "thriller": "Thriller",
                 "crime": "Crime", "science-fiction": "Science-fiction", "horror": "Horreur",
                 "romance": "Romance", "adventure": "Aventure", "fantasy": "Fantastique",
                 "mystery": "Mystère", "family": "Famille", "anime": "Animé", "sports": "Sport",
                 "supernatural": "Surnaturel", "war": "Guerre", "history": "Histoire", "western": "Western",
                 "music": "Musique", "medical": "Médical", "legal": "Judiciaire", "espionage": "Espionnage",
                 "children": "Enfants", "documentary": "Documentaire"}

    def _find_info(self, kind, title, year):
        """résumé, genres, âge conseillé, durée"""
        info = {"desc": "", "genres": [], "rating": "", "minutes": 0, "year": ""}
        if kind == "film":
            for country, lang in (("FR", "fr_fr"), ("US", "en_us")):
                try:
                    r = self._itunes_movie_best(title, year, country, lang)
                except Exception:
                    r = None
                if r:
                    info["desc"] = info["desc"] or r.get("longDescription") or r.get("shortDescription") or ""
                    if not info["genres"] and r.get("primaryGenreName"):
                        info["genres"] = [r["primaryGenreName"]]
                    info["rating"] = info["rating"] or r.get("contentAdvisoryRating", "")
                    info["minutes"] = info["minutes"] or int((r.get("trackTimeMillis") or 0) / 60000)
                    info["year"] = info["year"] or (r.get("releaseDate") or "")[:4]
                if info["desc"] and country == "FR":
                    break
        else:
            try:
                url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
                    {"term": title, "media": "tvShow", "entity": "tvSeason", "limit": 10, "country": "FR", "lang": "fr_fr"})
                for r in self._json(url).get("results", []):
                    name = re.sub(r",?\s*(saison|season)\s*\d+.*$", "", r.get("collectionName", ""), flags=re.I)
                    if similar(title, name) >= 0.8 or similar(title, r.get("artistName", "")) >= 0.85:
                        info["desc"] = r.get("longDescription") or ""
                        if r.get("primaryGenreName"):
                            info["genres"] = [r["primaryGenreName"]]
                        info["rating"] = r.get("contentAdvisoryRating", "")
                        break
            except Exception:
                pass
            try:
                res = self._json("https://api.tvmaze.com/search/shows?" + urllib.parse.urlencode({"q": title}))
                for r in res:
                    sh = r.get("show") or {}
                    if similar(title, sh.get("name", "")) >= 0.8:
                        if not info["desc"]:
                            info["desc"] = re.sub(r"<[^>]+>", "", sh.get("summary") or "").strip()
                        if not info["genres"]:
                            info["genres"] = [self.GENRES_FR.get(g.lower(), g) for g in sh.get("genres") or []]
                        info["minutes"] = sh.get("averageRuntime") or sh.get("runtime") or 0
                        info["year"] = (sh.get("premiered") or "")[:4]
                        break
            except Exception:
                pass
        if not info["desc"]:
            for lang in ("fr", "en"):
                try:
                    hint = ("série télévisée" if kind == "serie" else "film") if lang == "fr" else ("TV series" if kind == "serie" else "film")
                    url = "https://%s.wikipedia.org/w/api.php?" % lang + urllib.parse.urlencode({
                        "action": "query", "format": "json", "generator": "search",
                        "gsrsearch": ("%s %s %s" % (title, hint, year or "")).strip(), "gsrlimit": 3,
                        "prop": "extracts", "exintro": 1, "explaintext": 1, "exsentences": 3})
                    pages = (self._json(url).get("query") or {}).get("pages") or {}
                    for pg in sorted(pages.values(), key=lambda x: x.get("index", 99)):
                        if similar(title, pg.get("title", "")) >= 0.85 and pg.get("extract"):
                            info["desc"] = pg["extract"].strip()
                            break
                except Exception:
                    pass
                if info["desc"]:
                    break
        info["desc"] = info["desc"][:600]
        return info

    def info(self, kind, title, year):
        with self.lock:
            e = self._load().get(self.key(kind, title, year)) or {}
        return e.get("info") or {}

    def _fill_info(self, kind, title, year):
        k = self.key(kind, title, year)
        inf = self._find_info(kind, title, year)
        with self.lock:
            e = self._load().get(k)
            if e is not None:
                e["info"] = inf
                self._save()

    def trailer(self, kind, title, year):
        k = self.key(kind, title, year)
        with self.lock:
            e = self._load().get(k) or {}
        # même avec ta propre image : bande-annonce en français, résumé et noms des épisodes
        redo = kind == "film" and e.get("tfr") and not e.get("t3")
        if redo:
            e = dict(e, tfr=0)                         # ancienne recherche (sans les règles des suites) : on refait
        if self.enabled and norm(title) and (not e.get("tfr") or "trailers" not in e or (kind == "serie" and e.get("epsfr") != 2)) \
                and time.time() - e.get("tmeta", 0) > (600 if redo or (kind == "serie" and e.get("epsfr") != 2) else 6 * 3600):
            self._ask(("meta", kind, title, year))
        yt = self._yt(kind, title, year, e)
        if yt:
            return yt[0]["u"]                      # la bande-annonce YouTube, gardée sur le PC
        return e.get("trailer", "") if e.get("tfr") else ""

    yt = None

    def _yt(self, kind, title, year, e):
        if self.yt is None:
            return []
        seasons = set()
        for kk in (e.get("eps") or {}):
            try:
                seasons.add(int(str(kk).split("-")[0]))
            except ValueError:
                pass
        for t in e.get("trailers") or []:
            m = re.match(r"Saison (\d+)", t.get("t", ""))
            if m:
                seasons.add(int(m.group(1)))
        try:
            return self.yt.get(kind, title, year, seasons)
        except Exception:
            return []

    def trailers(self, kind, title, year):
        with self.lock:
            e = self._load().get(self.key(kind, title, year)) or {}
        mine = e.get("trailers") or [] if e.get("tfr") and (kind != "film" or e.get("t3")) else []
        yt = self._yt(kind, title, year, e)
        if not yt:
            return mine
        have = set(t["t"] for t in yt)
        return yt + [t for t in mine if t.get("t") not in have]

    def _fill_meta(self, kind, title, year):
        k = self.key(kind, title, year)
        tr = self._find_trailer(kind, title, year)
        inf = None
        with self.lock:
            e = self._load().get(k)
            need_info = not (e or {}).get("info")
        if need_info:
            try:
                inf = self._find_info(kind, title, year)
            except Exception:
                inf = None
        eps = {}
        if kind == "serie":
            try:
                got = self._tvmaze(title, year, kind)          # images des épisodes (+ noms en anglais)
                if got and got[1]:
                    eps = got[1]
            except Exception:
                pass
            try:
                self._season_prev = {}
                for kk, v in self._itunes_eps_fr(title).items():   # noms, résumés et durées en français
                    eps.setdefault(kk, {}).update(v)
            except Exception:
                pass
        # toutes les bandes-annonces (une par saison pour une série), en français
        trailers = []
        if kind == "serie":
            for sn in sorted(self._season_prev):
                _n, u, img = self._season_prev[sn]
                trailers.append({"t": "Saison %d : bande-annonce" % sn, "u": u, "img": img or ""})
            if not tr and trailers:
                tr = trailers[0]["u"]
        elif tr:
            trailers.append({"t": "Bande-annonce", "u": tr, "img": ""})
        with self.lock:
            db = self._load()
            e = db.get(k)
            if e is None:
                e = db[k] = {"t": 0, "file": ""}               # t = 0 : la recherche d'affiche reste possible
            e["trailer"] = tr or e.get("trailer", "") if tr else ""
            e["tfr"] = 1
            e["t3"] = 1
            e["tmeta"] = time.time()
            e["trailers"] = trailers
            if inf:
                e["info"] = inf
            if kind == "serie":
                if eps:
                    old = e.get("eps") or {}
                    for kk, v in eps.items():
                        old.setdefault(kk, {}).update(v)
                    e["eps"] = old
                e["epsfr"] = 2
            self._save()
        if tr and self.on_log:
            self.on_log("Bande-annonce en français trouvée : " + title)

    def _itunes_eps_fr(self, title):
        """noms des épisodes en français (boutique française), avec résumé et durée : {"saison-épisode": {...}}"""
        out = {}

        def query(term):
            url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
                {"term": term, "media": "tvShow", "entity": "tvEpisode", "limit": 200, "country": "FR", "lang": "fr_fr"})
            return self._json(url).get("results", [])
        results = query(title)
        if len(results) >= 150:
            # longue série (ex. Shameless) : on cherche aussi saison par saison pour ne rater aucun épisode
            empty = 0
            for sn in range(1, 31):
                try:
                    got = query("%s saison %d" % (title, sn))
                except Exception:
                    got = []
                got = [r for r in got if re.search(r"(?:saison|season)\s*%d\b" % sn, r.get("collectionName", ""), re.I)]
                results += got
                empty = 0 if got else empty + 1
                if empty >= 2:
                    break
        for r in results:
            coll = r.get("collectionName", "")
            show = re.sub(r",?\s*(saison|season)\s*\d+.*$", "", coll, flags=re.I)
            show = re.sub(r"\s*[\(\[][^\)\]]*[\)\]]", "", show).strip()      # « Shameless (US) » -> « Shameless »
            if "vost" in coll.lower() and "%d-%d" % (int(re.search(r"(?:saison|season)\s*(\d+)", coll, re.I).group(1)) if re.search(r"(?:saison|season)\s*(\d+)", coll, re.I) else 1, int(r.get("trackNumber") or 0)) in out:
                continue                                                     # la version VF passe avant la VOST
            if not (similar(title, show) >= 0.85 or similar(title, r.get("artistName", "")) >= 0.85):
                continue
            n = r.get("trackNumber")
            if not n:
                continue
            m = re.search(r"(?:saison|season)\s*(\d+)", coll, re.I)
            sn = int(m.group(1)) if m else 1
            name = re.sub(r"^\s*(?:épisode|episode|ep\.?)\s*\d+\s*[:.\-–]\s*", "", r.get("trackName") or "", flags=re.I).strip()
            out["%d-%d" % (sn, int(n))] = {"name": name, "fr": 1, "desc": (r.get("longDescription") or r.get("shortDescription") or "")[:500],
                                           "min": int((r.get("trackTimeMillis") or 0) / 60000)}
            # bande-annonce de la saison : l'aperçu du premier épisode de chaque saison
            if r.get("previewUrl"):
                cur = self._season_prev.get(sn)
                if cur is None or int(n) < cur[0]:
                    self._season_prev[sn] = (int(n), r["previewUrl"], self._big_artwork(r.get("artworkUrl100") or ""))
        return out

    _season_prev = {}

    def _fill_trailer(self, kind, title, year):
        k = self.key(kind, title, year)
        t = self._find_trailer(kind, title, year)
        with self.lock:
            e = self._load().get(k)
            if e is not None:
                e["trailer"] = t
                self._save()
        if t and self.on_log:
            self.on_log("Bande-annonce trouvée : " + title)

    def _itunes_movie_us(self, title, year, kind):
        return self._itunes_movie(title, year, kind, country="US", lang="en_us")

    def _itunes_tv(self, title, year, kind):
        url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
            {"term": title, "media": "tvShow", "entity": "tvSeason", "limit": 10, "country": "FR", "lang": "fr_fr"})
        for r in self._json(url).get("results", []):
            name = re.sub(r",?\s*(saison|season)\s*\d+.*$", "", r.get("collectionName", ""), flags=re.I)
            if similar(title, name) >= 0.8 or similar(title, r.get("artistName", "")) >= 0.85:
                return self._big_artwork(r.get("artworkUrl100")), None
        return None

    def _tvmaze(self, title, year, kind):
        res = self._json("https://api.tvmaze.com/search/shows?" + urllib.parse.urlencode({"q": title}))
        best, score = None, 0
        for r in res:
            show = r.get("show") or {}
            s = similar(title, show.get("name", ""))
            py = (show.get("premiered") or "")[:4]
            if year and py == year:
                s += 0.3
            if s > score:
                best, score = show, s
        if not best or score < 0.8:
            return None
        img = (best.get("image") or {}).get("original") or (best.get("image") or {}).get("medium")
        eps = {}
        try:
            for e in self._json("https://api.tvmaze.com/shows/%d/episodes" % best["id"]):
                if e.get("season") is None or e.get("number") is None:
                    continue
                im = e.get("image") or {}
                eps["%d-%d" % (e["season"], e["number"])] = {"name": e.get("name") or "",
                                                              "url": im.get("medium") or im.get("original") or ""}
        except Exception:
            pass
        return img, eps

    def _wikipedia_en(self, title, year, kind):
        return self._wikipedia(title, year, kind, lang="en")

    def _wikipedia(self, title, year, kind, lang="fr"):
        if lang == "fr":
            hint = "série télévisée" if kind == "serie" else "film"
        else:
            hint = "TV series" if kind == "serie" else "film"
        q = "%s %s %s" % (title, hint, year or "")
        url = "https://%s.wikipedia.org/w/api.php?" % lang + urllib.parse.urlencode({
            "action": "query", "format": "json", "generator": "search", "gsrsearch": q.strip(),
            "gsrlimit": 5, "prop": "pageimages", "piprop": "thumbnail", "pithumbsize": 600,
            "pilicense": "any"})
        pages = (self._json(url).get("query") or {}).get("pages") or {}
        for p in sorted(pages.values(), key=lambda p: p.get("index", 99)):
            if similar(title, p.get("title", "")) >= 0.85 and p.get("thumbnail", {}).get("source"):
                src = p["thumbnail"]["source"]
                if src.lower().endswith((".jpg", ".jpeg", ".png")):
                    return src, None
        return None


class Credits:
    """La fiche détaillée d'un film / d'une série / d'un animé : qui l'a réalisé, les acteurs et les voix
    (avec leur photo et le personnage joué), le pays, le studio… Et pour chaque personne : ses autres films.
    Sources gratuites, sans clé : TVmaze pour les séries et animés, Wikidata pour les films.
    Si tu mets une clé TMDB dans FLIXORA Server (Paramètres), TMDB passe en premier (plus complet, en français)."""
    FILM_TYPES = "wd:Q11424 wd:Q202866 wd:Q24862 wd:Q506240 wd:Q20650540 wd:Q17517379 wd:Q29168811 wd:Q1261214"
    SERIE_TYPES = "wd:Q5398426 wd:Q63952888 wd:Q581714 wd:Q1259759 wd:Q117467246 wd:Q15416"
    UA = "FLIXORA/1.0 (math_0235; films perso)"

    def __init__(self, app):
        self.app = app
        self.lock = threading.Lock()
        self.busy = set()
        self._db = None

    # ---------- cache sur le PC (les infos ne changent pas : on ne redemande pas à Internet)
    def _file(self):
        return os.path.join(self.app.library.cache_dir, "credits.json")

    def _load(self):
        if self._db is None:
            try:
                with open(self._file(), encoding="utf-8") as f:
                    self._db = json.load(f)
            except Exception:
                self._db = {}
        return self._db

    def _save(self):
        try:
            tmp = self._file() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._db, f, ensure_ascii=False)
            os.replace(tmp, self._file())
        except Exception:
            pass

    def _cached(self, key, days_ok=60, days_none=3):
        with self.lock:
            e = self._load().get(key)
        if not e:
            return None
        age = time.time() - e.get("at", 0)
        if e.get("v") is None and age > days_none * 86400:
            return None
        if age > days_ok * 86400:
            return None
        return e

    def _put(self, key, v):
        with self.lock:
            self._load()[key] = {"at": int(time.time()), "v": v}
            self._save()

    def _bg(self, key, fn):
        """on cherche en arrière-plan : la page s'affiche tout de suite, les infos arrivent 1 ou 2 secondes après"""
        with self.lock:
            if key in self.busy:
                return
            self.busy.add(key)

        def run():
            try:
                v = fn()
            except Exception:
                v = None
            self._put(key, v)
            with self.lock:
                self.busy.discard(key)
        threading.Thread(target=run, daemon=True).start()

    # ---------- petits outils réseau
    def _json(self, url, data=None, headers=None):
        h = {"User-Agent": self.UA, "Accept": "application/json"}
        h.update(headers or {})
        req = urllib.request.Request(url, data=data, headers=h)
        import ssl
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.URLError as e:
            if not isinstance(getattr(e, "reason", None), ssl.SSLError):
                raise
        ctx = ssl.create_default_context()
        try:
            ctx.load_default_certs()
            with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception:
            with urllib.request.urlopen(req, timeout=15, context=ssl._create_unverified_context()) as r:
                return json.loads(r.read().decode("utf-8"))

    def _sparql(self, q):
        url = "https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"})
        return self._json(url, headers={"Accept": "application/sparql-results+json"}).get("results", {}).get("bindings", [])

    @staticmethod
    def _v(b, k):
        return (b.get(k) or {}).get("value", "")

    @staticmethod
    def _commons(url, w=240):
        if not url:
            return ""
        url = url.replace("http://", "https://")
        return url + ("&" if "?" in url else "?") + "width=%d" % w

    @staticmethod
    def _q(s):
        return str(s or "").replace("\\", "").replace('"', "")

    def _tmdb_key(self):
        k = str(self.app.cfg.get("tmdb_key") or "").strip()
        return k if re.match(r"^[A-Za-z0-9.\-_]{20,400}$", k) else ""

    def _tmdb(self, path, **params):
        k = self._tmdb_key()
        headers = {}
        if len(k) > 40:                                  # jeton « lecture » (v4)
            headers["Authorization"] = "Bearer " + k
        else:
            params["api_key"] = k
        params.setdefault("language", "fr-FR")
        return self._json("https://api.themoviedb.org/3" + path + "?" + urllib.parse.urlencode(params), headers=headers)

    # ---------- la fiche d'un titre
    def get(self, kind, title, year, anime=False):
        """renvoie les infos si on les a, sinon None (et on les cherche en arrière-plan)"""
        key = "t2|%s|%s|%s" % (kind, norm(title), year or "")
        e = self._cached(key)
        if e is not None:
            return e.get("v") or {}
        self._bg(key, lambda: self._find(kind, title, year, anime))
        return None

    def _find(self, kind, title, year, anime):
        out = None
        if self._tmdb_key():
            try:
                out = self._tmdb_title(kind, title, year)
            except Exception:
                out = None
        if not out and kind == "serie":
            try:
                out = self._tvmaze_title(title, year, anime)
            except Exception:
                out = None
        if not out:
            try:
                out = self._wd_title(kind, title, year)
            except Exception:
                out = None
        return out

    def _tmdb_title(self, kind, title, year):
        tv = kind == "serie"
        p = {"query": title}
        if year:
            p["first_air_date_year" if tv else "year"] = year
        res = self._tmdb("/search/tv" if tv else "/search/movie", **p).get("results") or []
        if not res and year:
            res = self._tmdb("/search/tv" if tv else "/search/movie", query=title).get("results") or []
        res = [r for r in res if max(self._close(title, r.get("title") or r.get("name") or ""), self._close(title, r.get("original_title") or r.get("original_name") or "")) >= 0.8]
        if not res:
            return None
        tid = res[0]["id"]
        d = self._tmdb(("/tv/%d" if tv else "/movie/%d") % tid, append_to_response="aggregate_credits,credits" if tv else "credits")
        cr = d.get("aggregate_credits") or d.get("credits") or {}
        cast = []
        for c in (cr.get("cast") or [])[:24]:
            role = c.get("character") or ", ".join(r.get("character", "") for r in (c.get("roles") or [])[:2] if r.get("character"))
            cast.append({"n": c.get("name", ""), "c": role or "", "img": ("https://image.tmdb.org/t/p/w185" + c["profile_path"]) if c.get("profile_path") else "",
                         "p": "t%d" % c["id"]})
        dirs = [{"n": x.get("name", ""), "p": "t%d" % x["id"]} for x in (d.get("created_by") or [])]
        if not dirs:
            dirs = [{"n": x.get("name", ""), "p": "t%d" % x["id"]} for x in (cr.get("crew") or []) if x.get("job") == "Director"][:3]
        return {"src": "TMDB", "dir": dirs, "dirl": "Création" if tv and d.get("created_by") else "Réalisation", "cast": cast,
                "country": [c.get("name", "") for c in (d.get("production_countries") or [])][:3],
                "studio": [c.get("name", "") for c in (d.get("production_companies") or d.get("networks") or [])][:3],
                "orig": d.get("original_title") or d.get("original_name") or "", "lang": (d.get("original_language") or "").upper(),
                "status": d.get("status") or "", "tag": d.get("tagline") or ""}

    @staticmethod
    def _close(a, b):
        """le bon titre ? (« Zoom 100 » ne doit pas tomber sur une autre série au nom proche)"""
        a, b = norm(a), norm(b)
        if not a or not b:
            return 0
        if a == b:
            return 1
        short, long_ = a, b                                       # a = notre titre (souvent plus court que le vrai)
        if len(short) > len(long_):
            return difflib.SequenceMatcher(None, a, b).ratio()
        if long_.startswith(short + " ") and len(short) >= 4:     # « Zom 100 » → « Zom 100 Bucket List of the Dead »
            return 0.9
        r = difflib.SequenceMatcher(None, a, b).ratio()
        # petite faute dans le nom du dossier (« Zoom 100 ») : on compare avec le début du vrai titre
        ws = len(short.split())
        if len(short) >= 5 and ws >= 1:
            head = " ".join(long_.split()[:ws])
            if difflib.SequenceMatcher(None, short, head).ratio() >= 0.9:
                r = max(r, 0.82)
        return r

    def _tvmaze_title(self, title, year, anime=False):
        res = self._json("https://api.tvmaze.com/search/shows?" + urllib.parse.urlencode({"q": title}))[:10]
        best, best_sc = None, 0
        for r in res:
            sh = r.get("show") or {}
            sc = max(self._close(title, sh.get("name", "")), max([self._close(title, a.get("name", "")) for a in (sh.get("_embedded") or {}).get("akas") or []] or [0]))
            if year and (sh.get("premiered") or "")[:4] == str(year):
                sc += 0.15
            if anime:
                sc += 0.1 if (sh.get("type") == "Animation" and sh.get("language") == "Japanese") else -0.2
            if sc > best_sc:
                best, best_sc = sh, sc
        if not best or best_sc < 0.8:
            return None
        pick = best
        sh = self._json("https://api.tvmaze.com/shows/%d?embed[]=cast&embed[]=crew" % pick["id"])
        emb = sh.get("_embedded") or {}
        cast = []
        for c in (emb.get("cast") or [])[:24]:
            pe, ch = c.get("person") or {}, c.get("character") or {}
            img = (pe.get("image") or {}).get("medium") or (ch.get("image") or {}).get("medium") or ""
            cast.append({"n": pe.get("name", ""), "c": ch.get("name", "") + (" (voix)" if c.get("voice") else ""), "img": img.replace("http://", "https://"),
                         "p": "m%d" % pe.get("id", 0)})
        dirs = [{"n": (x.get("person") or {}).get("name", ""), "p": "m%d" % (x.get("person") or {}).get("id", 0)}
                for x in (emb.get("crew") or []) if x.get("type") in ("Creator", "Developer")][:3]
        net = sh.get("network") or sh.get("webChannel") or {}
        country = ((net.get("country") or {}).get("name")) or ""
        return {"src": "TVmaze", "dir": dirs, "dirl": "Création", "cast": cast, "country": [country] if country else [],
                "studio": [net.get("name")] if net.get("name") else [], "orig": "", "lang": sh.get("language") or "", "status":
                {"Ended": "Terminée", "Running": "En cours", "To Be Determined": "À suivre", "In Development": "En préparation"}.get(sh.get("status"), "")}

    def _wd_title(self, kind, title, year):
        types = self.SERIE_TYPES if kind == "serie" else self.FILM_TYPES
        q = """SELECT ?f ?fLabel ?y WHERE {
          SERVICE wikibase:mwapi { bd:serviceParam wikibase:api "EntitySearch"; wikibase:endpoint "www.wikidata.org";
            mwapi:search "%s"; mwapi:language "fr". ?f wikibase:apiOutputItem mwapi:item. ?num wikibase:apiOrdinal true. }
          ?f wdt:P31 ?t. VALUES ?t { %s }
          OPTIONAL { ?f wdt:P577 ?d. BIND(YEAR(?d) AS ?y) }
          SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
        } ORDER BY ?num LIMIT 30""" % (self._q(title), types)
        rows = [r for r in self._sparql(q) if self._close(title, self._v(r, "fLabel")) >= 0.8]
        if not rows:
            return None
        pick = None
        if year:
            for r in rows:
                try:
                    if abs(int(self._v(r, "y") or 0) - int(year)) <= 1:
                        pick = self._v(r, "f")
                        break
                except ValueError:
                    pass
        pick = (pick or self._v(rows[0], "f")).rsplit("/", 1)[-1]
        q = """SELECT ?k ?p ?pLabel ?img ?role WHERE {
          { wd:%s wdt:P57 ?p. BIND("dir" AS ?k) } UNION { wd:%s wdt:P170 ?p. BIND("crea" AS ?k) } UNION
          { wd:%s p:P161 ?st. ?st ps:P161 ?p. BIND("cast" AS ?k) OPTIONAL { ?st pq:P453 ?c. ?c rdfs:label ?role. FILTER(LANG(?role) = "fr") }
            OPTIONAL { ?st pq:P4633 ?role } } UNION
          { wd:%s p:P725 ?st. ?st ps:P725 ?p. BIND("voice" AS ?k) OPTIONAL { ?st pq:P453 ?c. ?c rdfs:label ?role. FILTER(LANG(?role) = "fr") }
            OPTIONAL { ?st pq:P4633 ?role } }
          OPTIONAL { ?p wdt:P18 ?img }
          SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
        } LIMIT 120""" % (pick, pick, pick, pick)
        cast, dirs, seen = [], [], set()
        for r in self._sparql(q):
            pid = self._v(r, "p").rsplit("/", 1)[-1]
            k = self._v(r, "k")
            name = self._v(r, "pLabel")
            if not name or re.match(r"^Q\d+$", name):
                continue
            if k in ("dir", "crea"):
                if pid not in [d["p"][1:] for d in dirs]:
                    dirs.append({"n": name, "p": "w" + pid})
                continue
            if (pid, k) in seen or len(cast) >= 24:
                continue
            seen.add((pid, k))
            role = self._v(r, "role")
            cast.append({"n": name, "c": (role + " (voix)" if role else "Voix") if k == "voice" else role, "img": self._commons(self._v(r, "img")), "p": "w" + pid})
        cast.sort(key=lambda c: 0 if c["img"] else 1)
        q = """SELECT ?k ?xLabel ?o WHERE {
          { wd:%s wdt:P495 ?x. BIND("country" AS ?k) } UNION { wd:%s wdt:P272 ?x. BIND("studio" AS ?k) } UNION
          { wd:%s wdt:P364 ?x. BIND("lang" AS ?k) } UNION { wd:%s wdt:P1476 ?o. BIND("orig" AS ?k) }
          SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". } } LIMIT 30""" % (pick, pick, pick, pick)
        extra = {"country": [], "studio": [], "lang": [], "orig": ""}
        for r in self._sparql(q):
            k = self._v(r, "k")
            if k == "orig":
                extra["orig"] = extra["orig"] or self._v(r, "o")
            elif self._v(r, "xLabel") and self._v(r, "xLabel") not in extra[k]:
                extra[k].append(self._v(r, "xLabel"))
        if not cast and not dirs:
            return None
        return {"src": "Wikidata", "dir": dirs[:3], "dirl": "Réalisation" if kind != "serie" else "Création", "cast": cast,
                "country": extra["country"][:3], "studio": extra["studio"][:3], "lang": ", ".join(extra["lang"][:2]),
                "orig": extra["orig"] if norm(extra["orig"]) != norm(title) else ""}

    # ---------- une personne : sa photo, quelques mots, et ses autres films / séries
    def person(self, pid):
        pid = str(pid or "")
        if not re.match(r"^(t|m)\d{1,10}$|^wQ\d{1,12}$", pid):
            return {}
        key = "p|" + pid
        e = self._cached(key, days_ok=30)
        if e is not None:
            return e.get("v") or {}
        self._bg(key, lambda: self._person(pid))
        return None

    def _person(self, pid):
        if pid[0] == "t" and self._tmdb_key():
            d = self._tmdb("/person/%s" % pid[1:], append_to_response="combined_credits")
            known, seen = [], set()
            cc = d.get("combined_credits") or {}
            for c in sorted((cc.get("cast") or []) + [x for x in (cc.get("crew") or []) if x.get("job") in ("Director", "Creator")],
                            key=lambda x: -(x.get("popularity") or 0)):
                t = c.get("title") or c.get("name") or ""
                if not t or norm(t) in seen:
                    continue
                seen.add(norm(t))
                known.append({"t": t, "y": (c.get("release_date") or c.get("first_air_date") or "")[:4], "k": "serie" if c.get("media_type") == "tv" else "film",
                              "img": ("https://image.tmdb.org/t/p/w342" + c["poster_path"]) if c.get("poster_path") else "", "c": c.get("character") or c.get("job") or ""})
                if len(known) >= 40:
                    break
            bio = d.get("biography") or ""
            return {"n": d.get("name", ""), "img": ("https://image.tmdb.org/t/p/w342" + d["profile_path"]) if d.get("profile_path") else "",
                    "bio": bio[:700], "born": (d.get("birthday") or "")[:4], "from": d.get("place_of_birth") or "", "known": known}
        if pid[0] == "m":
            pe = self._json("https://api.tvmaze.com/people/%s" % pid[1:])
            cr = self._json("https://api.tvmaze.com/people/%s/castcredits?embed[]=show&embed[]=character" % pid[1:])
            known, seen = [], set()
            for c in cr:
                sh = (c.get("_embedded") or {}).get("show") or {}
                t = sh.get("name") or ""
                if not t or norm(t) in seen:
                    continue
                seen.add(norm(t))
                known.append({"t": t, "y": (sh.get("premiered") or "")[:4], "k": "serie", "img": ((sh.get("image") or {}).get("medium") or "").replace("http://", "https://"),
                              "c": ((c.get("_embedded") or {}).get("character") or {}).get("name", "")})
            known.sort(key=lambda x: x["y"] or "0", reverse=True)
            return {"n": pe.get("name", ""), "img": ((pe.get("image") or {}).get("original") or (pe.get("image") or {}).get("medium") or "").replace("http://", "https://"),
                    "bio": "", "born": (pe.get("birthday") or "")[:4], "from": ((pe.get("country") or {}).get("name")) or "", "known": known[:40]}
        if pid[0] == "w":
            q = pid[1:]
            rows = self._sparql("""SELECT ?pLabel ?desc ?img ?born ?fromLabel WHERE { BIND(wd:%s AS ?p)
              OPTIONAL { ?p schema:description ?desc FILTER(LANG(?desc) = "fr") } OPTIONAL { ?p wdt:P18 ?img }
              OPTIONAL { ?p wdt:P569 ?b. BIND(YEAR(?b) AS ?born) } OPTIONAL { ?p wdt:P19 ?from }
              SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". } } LIMIT 1""" % q)
            info = rows[0] if rows else {}
            films = self._sparql("""SELECT ?f ?fLabel (MIN(?yy) AS ?y) (SAMPLE(?tt) AS ?t) WHERE {
              { ?f wdt:P161 wd:%s } UNION { ?f wdt:P725 wd:%s } UNION { ?f wdt:P57 wd:%s }
              ?f wdt:P31 ?tt. VALUES ?tt { %s %s }
              OPTIONAL { ?f wdt:P577 ?d. BIND(YEAR(?d) AS ?yy) }
              SERVICE wikibase:label { bd:serviceParam wikibase:language "fr,en". }
            } GROUP BY ?f ?fLabel ORDER BY DESC(?y) LIMIT 60""" % (q, q, q, self.FILM_TYPES, self.SERIE_TYPES))
            known, seen = [], set()
            serie_t = set(x.replace("wd:", "") for x in self.SERIE_TYPES.split())
            for r in films:
                t = self._v(r, "fLabel")
                if not t or re.match(r"^Q\d+$", t) or norm(t) in seen:
                    continue
                seen.add(norm(t))
                known.append({"t": t, "y": self._v(r, "y"), "k": "serie" if self._v(r, "t").rsplit("/", 1)[-1] in serie_t else "film", "img": "", "c": ""})
            return {"n": self._v(info, "pLabel"), "img": self._commons(self._v(info, "img"), 400), "bio": self._v(info, "desc"),
                    "born": self._v(info, "born"), "from": self._v(info, "fromLabel"), "known": known[:40]}
        return None


class YouTubeTrailers:
    """Bandes-annonces prises sur YouTube et gardées sur le PC : elles se lisent dans FLIXORA,
    sans jamais ouvrir YouTube. Une par film, une par saison pour les séries, en français si possible."""
    BAD = ("reaction", "réaction", "review", "critique", "fan made", "fanmade", "parodie", "concept", "explained",
           "résumé", "recap", "ending", "fin expliquée", "clip", "scene", "scène", "making of", "interview")
    # vidéos de jeux vidéo (ex. « Spree » qui donnait une vidéo GTA) : jamais pour un film ou une série
    GAME = re.compile(r"\b(gta|rockstar|gta ?v|gta ?5|gta ?6|gameplay|let'?s play|fortnite|minecraft|roblox|call of duty|warzone|fivem|rp|mod|mods|"
                      r"ps4|ps5|xbox|nintendo|switch|steam|speedrun|walkthrough|jeu vid[ée]o|video ?game|in-?game|machinima)\b", re.I)

    def __init__(self, cache_dir_fn, ffmpeg_fn, enabled_fn, on_log=None):
        self.cache_dir_fn = cache_dir_fn
        self.ffmpeg_fn = ffmpeg_fn
        self.enabled_fn = enabled_fn
        self.on_log = on_log
        self.lock = threading.Lock()
        self.q = queue.Queue()
        self.pending = set()
        self.index = None
        self.ydl = None
        self.broken_until = 0
        threading.Thread(target=self._worker, daemon=True).start()

    # ---- fichiers
    def folder(self):
        d = os.path.join(self.cache_dir_fn(), "bandes-annonces")
        os.makedirs(d, exist_ok=True)
        return d

    def _idx_path(self):
        return os.path.join(self.folder(), "index.json")

    def _load(self):
        if self.index is None:
            try:
                with open(self._idx_path(), encoding="utf-8") as f:
                    self.index = json.load(f)
            except Exception:
                self.index = {}
        return self.index

    def _save(self):
        try:
            tmp = self._idx_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.index or {}, f, ensure_ascii=False)
            os.replace(tmp, self._idx_path())
        except Exception:
            pass

    def path_of(self, name):
        name = os.path.basename(name)
        p = os.path.join(self.folder(), name)
        return p if re.match(r"^[0-9a-f]{16}\.mp4$", name) and os.path.isfile(p) else None

    @staticmethod
    def key(kind, title, year, season):
        return "%s|%s|%s|%s" % (kind, norm(title), year or "", season or 0)

    # ---- ce que le catalogue affiche
    def get(self, kind, title, year, seasons=()):
        """liste [{"t","u","img"}] des bandes-annonces déjà sur le PC ; les autres sont cherchées en fond"""
        if not norm(title):
            return []
        wanted = [0] if kind == "film" else (sorted(set(seasons)) or [1])
        out, ask = [], []
        with self.lock:
            db = self._load()
            mine = (perso()["titles"].get(("serie" if kind == "serie" else "film") + "|" + norm(title)) or {}).get("yt", "")
            forced = yt_id(mine)
            for sn in wanted:
                e = db.get(self.key(kind, title, year, sn)) or {}
                f = e.get("f")
                want_id = forced if forced and sn == wanted[0] else ""
                game = not want_id and bool(self.GAME.search(e.get("name") or "")) and not self.GAME.search(title)
                wrong = (not want_id and not game and e.get("f") and e.get("name") and not e.get("ok3")
                         and self._score(kind, title, year, sn, {"title": e["name"]}) < 1.5)
                if not want_id and e.get("f") and not wrong and not e.get("ok3"):
                    e["ok3"] = 1                      # vérifiée avec les nouvelles règles
                game = game or wrong                  # mauvaise bande-annonce (ex. un autre Spider-Man) : on en cherche une autre
                stale = (want_id and e.get("src") != want_id) or (not want_id and e.get("v") != 2 and not e.get("none")) or game
                if game:
                    f = None                          # la mauvaise vidéo (jeu vidéo) n'est plus montrée
                if stale and self.enabled_fn() and time.time() - e.get("asked", 0) > 600:
                    e["asked"] = time.time()
                    ask.append((sn, want_id))
                if f and os.path.isfile(os.path.join(self.folder(), f)) and not (want_id and e.get("src") != want_id):
                    out.append({"t": ("Saison %d : bande-annonce" % sn) if sn else "Bande-annonce",
                                "u": "/trailer/" + f, "img": "", "yt": 1})
                elif self.enabled_fn() and time.time() - e.get("at", 0) > (3 * 86400 if e.get("none") else 1800) and not stale:
                    ask.append((sn, want_id))
        for sn, wid in ask:
            self._ask((kind, title, year, sn, wid))
        return out

    def _ask(self, job):
        jk = repr(job)
        with self.lock:
            if jk in self.pending:
                return
            self.pending.add(jk)
        self.q.put((jk, job))

    def _worker(self):
        while True:
            jk, job = self.q.get()
            try:
                if time.time() > self.broken_until:
                    self._fetch(*job)
            except Exception as ex:
                with self.lock:
                    self._load()[self.key(*job[:4])] = {"none": 1, "at": time.time() - 3 * 86400 + 6 * 3600}
                    self._save()                      # on réessaie dans 6 heures
                if self.on_log:
                    self.on_log("Bande-annonce YouTube : %s" % str(ex)[:120])
            finally:
                with self.lock:
                    self.pending.discard(jk)

    # ---- outil yt-dlp (installé tout seul la première fois, mis à jour chaque semaine)
    def _python(self):
        exe = sys.executable or "python"
        if exe.lower().endswith("pythonw.exe"):
            alt = exe[:-len("pythonw.exe")] + "python.exe"
            if os.path.isfile(alt):
                exe = alt
        return exe

    def _tool(self):
        if self.ydl is not None:
            return self.ydl
        stamp = os.path.join(self.folder(), "yt-dlp-maj.txt")
        try:
            old = time.time() - os.path.getmtime(stamp) > 7 * 86400
        except OSError:
            old = True
        mod = None
        try:
            import yt_dlp as mod
        except Exception:
            mod = None
        if mod is not None and not old:
            self.ydl = mod
            return mod
        if self.on_log and mod is None:
            self.on_log("Installation de l'outil des bandes-annonces (une seule fois)…")
        flags = 0x08000000 if os.name == "nt" else 0
        try:
            r = subprocess.run([self._python(), "-m", "pip", "install", "--user", "-U", "--quiet", "yt-dlp"],
                               capture_output=True, timeout=600, creationflags=flags)
            err = (r.stderr or b"")[-200:].decode("utf-8", "ignore")
        except Exception as ex:
            err = str(ex)
        try:
            with open(stamp, "w") as f:
                f.write(str(time.time()))
        except Exception:
            pass
        if mod is not None:          # déjà là : la nouvelle version sert au prochain démarrage
            self.ydl = mod
            return mod
        import importlib
        import site
        try:
            site.addsitedir(site.getusersitepackages())
        except Exception:
            pass
        importlib.invalidate_caches()
        try:
            import yt_dlp as mod
            self.ydl = mod
            return mod
        except Exception:
            self.broken_until = time.time() + 3600
            raise RuntimeError("outil yt-dlp impossible à installer (%s)" % err)

    # ---- choix de la bonne vidéo
    ROMAN = {"ii": 2, "iii": 3, "iv": 4, "v": 5, "vi": 6, "vii": 7, "viii": 8, "ix": 9, "x": 10}
    OK_WORDS = set(("bande annonce annonces trailer trailers teaser officielle officiel official vf vff vost vostfr french francais "
                    "francaise hd 4k uhd 1080p final finale nouvelle new film movie the le la les de du des en un une version "
                    "au aux et sortie cinema cinemas sony pictures marvel disney netflix prime video warner universal paramount "
                    "gaumont pathe studio canal plus hbo max apple tv dvd blu ray bluray extended a l d s vo").split())

    def _seq(self, words):
        """numéro de suite à la fin du titre : « Spider-Man 2 » → 2, « Rocky III » → 3"""
        if not words:
            return 0
        w = words[-1]
        if w.isdigit() and 1 <= int(w) <= 12 and len(words) > 1:
            return int(w)
        return self.ROMAN.get(w, 0) if len(words) > 1 else 0

    def _score(self, kind, title, year, sn, v):
        sc0 = self._score0(kind, title, year, sn, v)
        if sc0 < 0:
            return sc0
        t = norm(v.get("title") or "").split()
        tw = norm(title).split()
        n = self._seq(tw)
        nums = set()
        for i, w in enumerate(t):
            if w.isdigit() and 1 <= int(w) <= 12:
                nums.add(int(w))
            elif w in self.ROMAN and i > 0:
                nums.add(self.ROMAN[w])
        if kind == "film":
            if n and n not in nums:
                return -1                             # « Spider-Man 2 » : la vidéo doit parler du 2
            if not n and nums - {1}:
                if any(x in nums for x in range(2, 10)):
                    sc0 -= 4                          # « Spider-Man » tout court : pas la bande-annonce du 2 ou du 3
        # mots qui ne sont pas dans le titre : sûrement un autre film de la même saga (No Way Home, Spider-Verse…)
        base = set(tw) | self.OK_WORDS | {str(year or "")}
        extra = [w for w in t if w not in base and not w.isdigit() and len(w) > 2 and w not in self.ROMAN]
        sc0 -= min(4, 0.9 * len(extra))
        return sc0

    def _score0(self, kind, title, year, sn, v):
        t = (v.get("title") or "")
        tl = norm(t).split()
        dur = v.get("duration") or 0
        if dur and not (25 <= dur <= 360):
            return -1
        words = [w for w in norm(title).split() if len(w) > 1 and w not in ("the", "le", "la", "les", "de", "du", "des", "l")]
        if words and sum(1 for w in words if w in tl) < max(1, int(len(words) * 0.75 + 0.5)):
            return -1
        if not re.search(r"bande|trailer|teaser|annonce", t, re.I):
            return -1
        low = t.lower()
        if any(b in low for b in self.BAD):
            return -1
        if self.GAME.search(t) and not self.GAME.search(title):
            return -1
        if len(words) <= 1 and year and str(year) not in t and not re.search(r"\bfilm\b|movie|cin[ée]ma", t, re.I):
            sc_short = -2                            # titre d'un seul mot : sans l'année ni « film », on se méfie
        else:
            sc_short = 0
        sc = 1.0
        if re.search(r"\bvf\b|fran[cç]ais|french|\bvff\b", t, re.I):
            sc += 2
        if re.search(r"vostfr|vost\b|\bvo\b|english", t, re.I):
            sc -= 1.5
        if kind == "serie" and sn:
            m = re.findall(r"(?:saison|season|\bs)\s*0?(\d+)", t, re.I)
            if m:
                sc += 2 if str(sn) in [x.lstrip("0") for x in m] else -5
            elif sn > 1:
                sc -= 1.5
        if year and str(year) in t:
            sc += 1.5
        other = [y for y in re.findall(r"\b(19[5-9]\d|20[0-4]\d)\b", t) if y != str(year or "")]
        if year and other:
            sc -= 3                                   # une autre année : sûrement une autre version (ex. Death Note)
        if kind == "film" and re.search(r"saison|season|s[ée]rie|series|anim[ée]|anime|[ée]pisode|opening|ending|\bova\b", t, re.I):
            sc -= 4                                   # le film, pas la série ou l'animé du même nom
        if kind == "serie" and re.search(r"\b(le film|the movie|movie)\b", t, re.I):
            sc -= 4
        if "officiel" in low or "official" in low:
            sc += 0.5
        return sc + sc_short

    def _fetch(self, kind, title, year, sn, force_id=""):
        if not self.enabled_fn():
            return
        yt = self._tool()
        k = self.key(kind, title, year, sn)
        if force_id:                                  # le lien YouTube que TU as choisi
            return self._download(yt, k, title, sn, {"id": force_id, "title": "ton choix"})
        if kind == "film":
            queries = ["%s %s bande annonce VF" % (title, year or ""), "%s %s bande annonce officielle" % (title, year or ""),
                       "%s %s trailer" % (title, year or "")]
        else:
            queries = ["%s saison %d bande annonce VF" % (title, sn or 1), "%s season %d trailer" % (title, sn or 1)]
        best, bs = None, 0.5
        base = {"quiet": True, "no_warnings": True, "noprogress": True}
        with yt.YoutubeDL(dict(base, extract_flat=True, skip_download=True)) as y:
            for q in queries:
                try:
                    info = y.extract_info("ytsearch10:" + re.sub(r"\s+", " ", q).strip(), download=False) or {}
                except Exception:
                    continue
                for i, v in enumerate(info.get("entries") or []):
                    sc = self._score(kind, title, year, sn, v) - i * 0.08
                    if sc > bs:
                        best, bs = v, sc
                if best and bs >= 2.5:
                    break
        if not best:
            with self.lock:
                self._load()[k] = {"none": 1, "at": time.time(), "v": 2}
                self._save()
            return
        return self._download(yt, k, title, sn, best)

    def _download(self, yt, k, title, sn, best):
        base = {"quiet": True, "no_warnings": True, "noprogress": True}
        vid = best.get("id") or ""
        name = hashlib.sha1(("%s|%s" % (k, vid)).encode("utf-8")).hexdigest()[:16]
        out = os.path.join(self.folder(), name)
        ff = self.ffmpeg_fn()
        opts = dict(base, outtmpl=out + ".%(ext)s", noplaylist=True, overwrites=True,
                    format=("bv*[height<=1080][ext=mp4][vcodec^=avc]+ba[ext=m4a]/bv*[height<=1080][ext=mp4]+ba[ext=m4a]/"
                            "b[ext=mp4][height<=1080]/b[height<=1080]") if ff else "b[ext=mp4]/b",
                    merge_output_format="mp4", max_filesize=400 * 1024 * 1024)
        if ff:
            opts["ffmpeg_location"] = ff
        with yt.YoutubeDL(opts) as y:
            y.download(["https://www.youtube.com/watch?v=" + vid])
        if not os.path.isfile(out + ".mp4"):
            for f in os.listdir(self.folder()):
                if f.startswith(name + ".") and not f.endswith((".part", ".ytdl", ".json")):
                    os.replace(os.path.join(self.folder(), f), out + ".mp4")
                    break
        if not os.path.isfile(out + ".mp4"):
            raise RuntimeError("téléchargement raté pour " + title)
        with self.lock:
            db = self._load()
            old = (db.get(k) or {}).get("f")
            db[k] = {"f": name + ".mp4", "at": time.time(), "src": vid, "name": best.get("title", ""), "v": 2, "ok3": 1}
            self._save()
        if old and old != name + ".mp4":
            try:
                os.remove(os.path.join(self.folder(), old))
            except OSError:
                pass
        if self.on_log:
            self.on_log("Bande-annonce ajoutée : %s%s" % (title, (" saison %d" % sn) if sn else ""))


# ----------------------------------------------------------------- catalogue
class Extraits:
    """« bande-annonce » maison : 1 minute du film prise vers le milieu (jamais le début ni la fin).
    Pour une série : un bout du dernier épisode sorti. Fait doucement, quand le PC ne sert à rien d'autre."""
    LEN = 60

    def __init__(self, server):
        self.server = server

    def folder(self):
        d = os.path.join(self.server.library.cache_dir, "extraits")
        os.makedirs(d, exist_ok=True)
        return d

    def path_of(self, iid):
        iid = re.sub(r"[^A-Za-z0-9_-]", "", iid or "")
        p = os.path.join(self.folder(), iid + ".mp4")
        return p if iid and os.path.isfile(p) and os.path.getsize(p) > 50000 else None

    def apply(self, items):
        """l'extrait vient du film lui-même : c'est toujours le bon. Il passe donc avant la bande-annonce trouvée
        sur Internet (qui peut être celle d'un autre film du même nom)."""
        try:
            for it in items:
                if it.get("kind") not in ("music", "clip") and self.path_of(it.get("id")) and not it.get("extrait"):
                    if it.get("trailer"):
                        it["trailer_web"] = it["trailer"]
                    it["trailer"] = "/trailer/x_%s.mp4" % it["id"]
                    it["extrait"] = 1
        except Exception:
            pass

    def _source(self, it):
        lib = self.server.library
        if it.get("type") == "serie":
            eps = []
            for ss in it.get("seasons") or []:
                for k, ep in enumerate(ss.get("episodes") or []):
                    eps.append((int(ss.get("n") or 0), k, ep.get("id")))
            for _n, _k, vid in sorted(eps, reverse=True):     # le dernier épisode sorti d'abord
                p = lib.media.get(vid)
                if p and not p.startswith(("http://", "https://")) and os.path.isfile(p):
                    return p
            return None
        for v in it.get("videos") or [{"id": it.get("id")}]:
            p = lib.media.get(v.get("id"))
            if p and not p.startswith(("http://", "https://")) and os.path.isfile(p):
                return p
        return None

    def make(self, it):
        src = self._source(it)
        ff, fp = find_tool("ffmpeg"), find_tool("ffprobe")
        if not src or not ff:
            return False
        info = (probe_cached(self.server.upscaler, fp, src) if fp and self.server.upscaler else {}) or {}
        dur = float(info.get("dur") or 0)
        if dur < 240:                                       # trop court pour un vrai extrait
            return False
        start = dur * (0.55 if it.get("type") != "serie" else 0.5)
        start = max(dur * 0.3, min(start, dur * 0.85 - self.LEN))
        out = os.path.join(self.folder(), it["id"] + ".mp4")
        tmp = out + ".part.mp4"
        idle = 0x00000040 if IS_WIN else 0
        cmd = [ff, "-y", "-v", "error", "-ss", "%.1f" % start, "-i", ff_source(src), "-t", str(self.LEN),
               "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(src),
               "-vf", "scale=-2:'min(720,ih)',format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "24",
               "-profile:v", "main", "-threads", "2", "-af", "afade=t=in:d=1,afade=t=out:st=%d:d=2" % (self.LEN - 2),
               "-c:a", "aac", "-b:a", "128k", "-ac", "2", "-movflags", "+faststart", tmp]
        try:
            subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=900,
                           creationflags=NO_WINDOW | idle)
        except Exception:
            pass
        if os.path.isfile(tmp) and os.path.getsize(tmp) > 50000:
            os.replace(tmp, out)
            return True
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False

    def loop(self):
        time.sleep(int(os.environ.get("FLX_XWAIT") or 420))  # rien au démarrage : le PC doit rester fluide
        tried = {}
        while True:
            try:
                busy = self.server.intros._pc_busy()
            except Exception:
                busy = False
            if busy:
                time.sleep(60)
                continue
            done = False
            try:
                lib = self.server.library
                items = [it for it in (getattr(lib, "local_items", None) or []) if it.get("kind") not in ("music", "clip")]
                items.sort(key=lambda i: -(i.get("added") or 0))       # les nouveautés d'abord
                for it in items:
                    if self.path_of(it.get("id")) or tried.get(it.get("id"), 0) > time.time() - 86400:
                        continue
                    tried[it["id"]] = time.time()
                    if self.make(it):
                        with lib.lock:
                            for c in lib.catalog.get("items") or []:
                                if c.get("id") == it["id"] and not c.get("extrait"):
                                    if c.get("trailer"):
                                        c["trailer_web"] = c["trailer"]
                                    c["trailer"] = "/trailer/x_%s.mp4" % it["id"]; c["extrait"] = 1
                            lib.catalog = dict(lib.catalog, time=int(time.time()))
                    done = True
                    break
            except Exception:
                pass
            time.sleep(20 if done else 600)


class IntroFinder:
    """« Passer l'intro » comme sur Netflix : on écoute le début des épisodes d'une saison
    et on repère le passage qui revient à l'identique (le générique de début)."""
    WIN = 0.25                      # une « note » toutes les 0,25 s
    LOOK = 600                      # on écoute les 10 premières minutes

    def __init__(self, server):
        self.server = server
        self.lock = threading.Lock()
        self.db = None

    def _path(self):
        return os.path.join(self.server.library.cache_dir, "intros.json")

    def load(self):
        if self.db is None:
            try:
                with open(self._path(), "r", encoding="utf-8") as f:
                    self.db = json.load(f)
            except Exception:
                self.db = {}
            if self.db.get("_v") != 2:               # nouvelle écoute plus fine : on réessaie les épisodes pas trouvés
                self.db = {k: v for k, v in self.db.items() if isinstance(v, list)}
                self.db["_v"] = 2
        return self.db

    def save(self):
        try:
            tmp = self._path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.db, f)
            os.replace(tmp, self._path())
        except Exception:
            pass

    def key(self, path):
        try:
            st = os.stat(path)
            return "%s|%d|%d" % (path.lower(), st.st_size, int(st.st_mtime))
        except OSError:
            return None

    def intro_of(self, path):
        k = self.key(path)
        if not k:
            return None
        m = self.manual(path)
        if m and "i" in m:                              # ce que TU as réglé passe avant tout
            return m["i"] if isinstance(m["i"], list) and len(m["i"]) == 2 else None
        v = self.load().get(k)
        return v if isinstance(v, list) and len(v) == 2 else None

    def outro_of(self, path):
        """début du générique de fin (en secondes), ou None"""
        k = self.key(path)
        if not k:
            return None
        m = self.manual(path)
        if m and "o" in m:
            return m["o"] if isinstance(m["o"], (int, float)) and m["o"] > 0 else None
        v = self.load().get("o|" + k)
        return v[0] if isinstance(v, list) and v else None

    def manual(self, path):
        """réglages faits à la main dans FLIXORA Server (clé : le chemin du fichier, pour survivre aux copies)"""
        try:
            return (self.load().get("_m") or {}).get(os.path.abspath(path).lower())
        except Exception:
            return None

    def set_manual(self, path, intro="keep", outro="keep"):
        """intro : [début, fin] ou None (pas de générique) ; outro : secondes ou None ; « keep » = ne change pas ;
        « auto » = revient à la détection automatique"""
        with self.lock:
            db = self.load()
            mm = db.setdefault("_m", {})
            k = os.path.abspath(path).lower()
            cur = dict(mm.get(k) or {})
            for name, val in (("i", intro), ("o", outro)):
                if val == "keep":
                    continue
                if val == "auto":
                    cur.pop(name, None)
                else:
                    cur[name] = val
            if cur:
                mm[k] = cur
            else:
                mm.pop(k, None)
            self.save()

    SUB = 5                         # chaque « note » est découpée en 5 petits bouts (0,05 s)

    LOOKE = 420                     # pour le générique de fin : les 7 dernières minutes

    def signature(self, path, tail=0):
        """énergie des graves et des aigus toutes les 0,05 s. Tout le calcul est fait par ffmpeg (rapide, priorité basse,
        un seul cœur) : avant, Python faisait ce calcul lui-même et ça faisait ramer tout le PC"""
        ff = find_tool("ffmpeg")
        if not ff:
            return None
        import array
        def env(lp):
            return "aeval=exprs='abs(val(0))':c=same,lowpass=f=%d,aresample=20,aformat=sample_fmts=flt:sample_rates=20:channel_layouts=mono" % lp
        # deux façons d'écouter (lissage 12 et 18) : si l'une rate le générique, l'autre le trouve
        graph = ("[0:a:0]aformat=channel_layouts=mono,aresample=8000,asplit=2[a][b];[a]lowpass=f=400,asplit=2[a1][a2];"
                 "[b]highpass=f=1500,asplit=2[b1][b2];[a1]" + env(12) + "[l1];[b1]" + env(12) + "[h1];[a2]" + env(18) + "[l2];[b2]" + env(18) + "[h2];"
                 "[l1][h1][l2][h2]amerge=inputs=4[o]")
        idle = 0x00000040 if IS_WIN else 0
        try:
            pre = ["-ss", "%.2f" % tail] if tail else []
            out = subprocess.run([ff, "-v", "error", "-threads", "1"] + pre + ["-t", str(self.LOOKE if tail else self.LOOK), "-i", path, "-vn", "-sn",
                                  "-filter_complex", graph, "-map", "[o]", "-f", "f32le", "-"],
                                 capture_output=True, timeout=600, creationflags=NO_WINDOW | idle).stdout
        except Exception:
            return None
        a = array.array("f")
        a.frombytes(out[: len(out) // 16 * 16])
        sub = [(a[i] * 1e6, a[i + 1] * 1e6, a[i + 2] * 1e6, a[i + 3] * 1e6) for i in range(0, len(a) - 3, 4)]
        return sub if len(sub) > 100 else None

    def notes(self, sub, phase=0, var=0):
        """« notes » de 0,25 s qui commencent au petit bout n° phase : le son monte ou descend"""
        if not sub:
            return []
        k, win = self.SUB, []
        for i in range(phase, len(sub) - k + 1, k):
            lo = hi = 0
            for x in sub[i:i + k]:
                lo += x[var * 2]
                hi += x[var * 2 + 1]
            win.append((lo, hi))
        if not win:
            return []
        tot = sorted(w[0] + w[1] for w in win)
        quiet = tot[len(tot) // 2] * 0.08           # « silence » par rapport au volume de l'épisode (pas un seuil fixe)
        sig = []
        for i in range(1, len(win)):
            lo, hi = win[i]
            p0, p1 = win[i - 1]
            sig.append((1 if lo > p0 else 0) | (2 if hi > p1 else 0) | (4 if lo + hi < quiet else 0))
        return sig

    def match_sub(self, sa, sb):
        """compare deux épisodes en essayant les 5 décalages fins (le générique ne tombe jamais pile au même quart de seconde)"""
        best = None
        for var in (0, 1):
            a = self.notes(sa, 0, var)
            for ph in range(self.SUB):
                m = self.match(a, self.notes(sb, ph, var))
                time.sleep(0.05)                           # laisse respirer le reste du programme
                if m and (best is None or m[1] - m[0] > best[1] - best[0]):
                    best = m
        return best

    def match(self, a, b):
        """le plus long passage commun (≥ 15 s) : (début dans a, fin dans a, début dans b, fin dans b) en secondes"""
        best = None
        W, need = 24, 20                                   # 6 s de « notes », 20 sur 24 identiques
        la, lb = len(a), len(b)
        for off in range(-lb + W, la - W):
            i0 = max(0, off)
            j0 = i0 - off
            ln = min(la - i0, lb - j0)
            if ln < W or (best and ln <= best[1] - best[0]):
                continue
            eq = [1 if a[i0 + k] == b[j0 + k] else 0 for k in range(ln)]
            run_s, cnt = None, sum(eq[:W])
            for k in range(W, ln + 1):
                good = cnt >= need
                if good and run_s is None:
                    run_s = k - W
                if (not good or k == ln) and run_s is not None:
                    end = k if good else k - 1
                    if best is None or end - run_s > best[1] - best[0]:
                        best = (i0 + run_s, i0 + end, j0 + run_s, j0 + end)
                    run_s = None
                if k < ln:
                    cnt += eq[k] - eq[k - W]
        if not best:
            return None
        # bords précis : on avance le début / recule la fin jusqu'à 3 « notes » identiques d'affilée
        sa, ea, sb, eb = best
        off = sa - sb

        def same(i):
            return 0 <= i < la and 0 <= i - off < lb and a[i] == b[i - off]
        while sa < ea and not (same(sa) and same(sa + 1) and same(sa + 2)):
            sa += 1
        while ea > sa and not (same(ea - 1) and same(ea - 2) and same(ea - 3)):
            ea -= 1
        sa, ea = sa + 1, ea - 1                             # marge de sécurité d'un quart de seconde
        if (ea - sa) * self.WIN < 15 or (ea - sa) * self.WIN > 150:
            return None
        return tuple(round(x * self.WIN, 1) for x in (sa, ea, sa - off, ea - off))

    def work(self):
        """cherche les intros des saisons pas encore écoutées (en fond, une saison à la fois)"""
        lib = self.server.library
        db = self.load()
        for it in list(lib.catalog.get("items") or []):
            if it.get("type") != "serie":
                continue
            allse = it.get("seasons") or []
            for se in allse:
                eps = [(e["id"], lib.media.get(e["id"])) for e in se.get("episodes") or []]
                eps = [(v, p) for v, p in eps if p and os.path.isfile(p)]     # seulement PC et clés USB
                # quelques épisodes des autres saisons : le générique est souvent le même d'une saison à l'autre
                far = []
                for se2 in allse:
                    if se2 is se:
                        continue
                    for e2 in (se2.get("episodes") or [])[:2]:
                        p2 = lib.media.get(e2["id"])
                        if p2 and os.path.isfile(p2):
                            far.append((e2["id"], p2))
                far = far[:4]
                if len(eps) < 2 and not (eps and far):
                    continue
                todo = [(v, p) for v, p in eps if self.key(p) not in db]
                if not todo:
                    if self._outros(it, se, eps, db):
                        return True
                    continue
                sigs = {}
                for v, p in eps[:8]:
                    sigs[v] = self.signature(p)
                found = 0
                for idx, (v, p) in enumerate(eps):
                    if self.key(p) in db:
                        continue
                    res = None
                    others = [x for x in eps[:8] if x[0] != v][:3]
                    if len(others) < 2:
                        others += far[:3 - len(others)]
                    mine = sigs.get(v) or self.signature(p)
                    for ov, op in others:
                        if ov not in sigs:
                            sigs[ov] = self.signature(op)
                        other = sigs.get(ov)
                        if mine and other:
                            m = self.match_sub(mine, other)
                            if m and (res is None or m[1] - m[0] > res[1] - res[0]):
                                res = [m[0], m[1]]
                    db[self.key(p)] = res or "aucune"
                    found += 1 if res else 0
                self.save()
                if found:
                    self.server.event("« Passer le générique » prêt pour %s (%s)" % (it.get("title"), se.get("name") or "saison"))
                    self._dirty = True              # le catalogue est remis à jour une seule fois à la fin (pas après chaque saison)
                return True                                 # une saison à la fois, pour ne pas charger le PC
        return False

    def _dur(self, path):
        try:
            fp = find_tool("ffprobe")
            up = self.server.upscaler
            return float(((probe_cached(up, fp, path) if fp and up else {}) or {}).get("dur") or 0)
        except Exception:
            return 0

    def _outros(self, it, se, eps, db):
        """générique de fin : le passage de fin qui revient d'un épisode à l'autre (séries et animés)"""
        todo = [(v, p) for v, p in eps if ("o|" + (self.key(p) or "")) not in db]
        if not todo or len(eps) < 2:
            return False
        tails, durs = {}, {}
        for v, p in eps[:8]:
            d = self._dur(p)
            durs[v] = d
            tails[v] = self.signature(p, tail=max(0.0, d - self.LOOKE)) if d > self.LOOKE + 60 else None
        found = 0
        for v, p in eps:
            k = self.key(p)
            if not k or ("o|" + k) in db:
                continue
            d = durs.get(v) or self._dur(p)
            mine = tails.get(v) if v in tails else (self.signature(p, tail=max(0.0, d - self.LOOKE)) if d > self.LOOKE + 60 else None)
            res = None
            for ov, op in [x for x in eps[:8] if x[0] != v][:3]:
                other = tails.get(ov)
                if mine and other:
                    m = self.match_sub(mine, other)
                    if m and (res is None or m[0] < res):
                        res = m[0]
            # début absolu ; un générique de fin doit commencer dans les 6 dernières minutes
            start = round(d - self.LOOKE + res, 1) if res is not None and d else None
            db["o|" + k] = [start] if start and d - start < 360 else "aucune"
            found += 1 if start else 0
        self.save()
        if found:
            self.server.event("Générique de fin repéré pour %s (%s)" % (it.get("title"), se.get("name") or "saison"))
            self._dirty = True
        return True

    def _pc_busy(self):
        """quelqu'un regarde, un jeu est lancé, ou la copie 4G tourne : on attend"""
        try:
            if GAME["on"] or time.time() - getattr(self.server, "last_stream", 0) < 300:
                return True
            lm = getattr(self.server, "light", None)
            return bool(lm and getattr(lm, "proc", None) and lm.proc.poll() is None)
        except Exception:
            return False

    def loop(self):
        time.sleep(240)                                   # rien au démarrage : le PC doit rester fluide
        last_scan = time.time()
        while True:
            if self._pc_busy():
                time.sleep(60)
                continue
            try:
                busy = self.work()
            except Exception:
                busy = False
            if getattr(self, "_dirty", False) and (not busy or time.time() - last_scan > 900):
                self._dirty = False
                last_scan = time.time()
                try:
                    self.server.library.scan()
                except Exception:
                    pass
            time.sleep(30 if busy else 600)


class Library:
    def __init__(self, server):
        self.server = server
        self.lock = threading.Lock()
        self.media = {}     # id -> chemin vidéo
        self.images = {}    # id -> chemin image
        self.catalog = {"items": []}
        self.thumb_queue = queue.Queue()
        self.thumb_pending = set()
        self.online = OnlinePosters(lambda: self.cache_dir,
                                    on_found=lambda t: server.event("Affiche trouvée sur internet : " + t),
                                    on_log=server.event)
        self.ffmpeg = find_tool("ffmpeg")
        self.online.yt = YouTubeTrailers(lambda: self.cache_dir, lambda: self.ffmpeg,
                                         lambda: self.online.enabled, on_log=server.event)
        if self.ffmpeg:
            threading.Thread(target=self._thumb_worker, daemon=True).start()

    @property
    def folder(self):
        return self.server.cfg["folder"]

    @property
    def cache_dir(self):
        d = os.path.join(self.folder, ".flixora_cache")
        os.makedirs(d, exist_ok=True)
        if IS_WIN:
            try:
                subprocess.call(["attrib", "+h", d], creationflags=NO_WINDOW)
            except Exception:
                pass
        return d

    def extra_roots(self):
        """dossiers en plus (clé USB, disque externe…) : [(étiquette, chemin)].
        L'étiquette suit la clé (numéro de série) : si Windows change sa lettre, les films gardent leur progression."""
        out = []
        meta = self.server.cfg.get("extra_meta") or {}
        for f in self.server.cfg.get("extra_folders") or []:
            f = os.path.normpath(str(f))
            mt = meta.get(f) or {}
            key = ("%s|%s" % (mt["serial"], mt.get("rel", ""))) if mt.get("serial") else f.lower()
            out.append(("+" + hashlib.sha1(key.lower().encode()).hexdigest()[:6], f))
        return out

    def rel(self, path):
        ap = os.path.abspath(path)
        for tag, root in self.extra_roots():
            r = os.path.abspath(root)
            if ap == r or ap.startswith(r.rstrip("\\/") + os.sep):
                return tag + "/" + os.path.relpath(ap, r)
        try:
            return os.path.relpath(path, self.folder)
        except ValueError:          # autre lecteur (G:, D:…) sans être dans la liste
            return "+" + hashlib.sha1(ap.lower().encode()).hexdigest()[:6] + "/" + os.path.basename(ap)

    def _img(self, item_id, path, video=None, online=None):
        """enregistre l'image d'un élément et renvoie sa version (ou '')
        ordre : ton image (si elle est assez nette) > affiche HD trouvée sur internet > image tirée de la vidéo"""
        if online and not perso().get("auto_posters", True):
            online = None                       # affiches automatiques coupées : seulement tes images
        if not path and online:
            path = self.online.poster(*online)
        if path:
            self.images[item_id] = path
            try:
                return str(int(os.path.getmtime(path)))
            except Exception:
                return "1"
        if video and self.ffmpeg:
            thumb = os.path.join(self.cache_dir, item_id + ".jpg")
            if os.path.isfile(thumb) and os.path.getsize(thumb) > 0:
                self.images[item_id] = thumb
                return "auto" + str(int(os.path.getmtime(thumb)))
            if item_id not in self.thumb_pending:
                self.thumb_pending.add(item_id)
                self.thumb_queue.put((item_id, video, thumb))
        return ""

    def _thumb_worker(self):
        while True:
            item_id, video, thumb = self.thumb_queue.get()
            try:
                times = (None,) if is_audio(video) else ("00:03:00", "00:00:20", "00:00:02", None)
                for t in times:
                    subprocess.call(
                        [self.ffmpeg, "-y", "-loglevel", "error"] + (["-ss", t] if t else []) + ["-i", ff_source(video),
                         "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "4", thumb],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                        creationflags=NO_WINDOW, timeout=60,
                    )
                    if os.path.isfile(thumb) and os.path.getsize(thumb) > 0:
                        break
                if os.path.isfile(thumb) and os.path.getsize(thumb) > 0:
                    self._thumb_ready(item_id, thumb)
            except Exception:
                pass
            self.thumb_pending.discard(item_id)

    def _thumb_ready(self, item_id, thumb):
        """l'image tirée de la vidéo est prête : l'affiche apparaît tout de suite (plus besoin d'attendre une nouvelle analyse)"""
        if self.images.get(item_id) and os.path.isfile(self.images[item_id]):
            return
        self.images[item_id] = thumb
        ver = "auto" + str(int(os.path.getmtime(thumb)))
        changed = False
        with self.lock:
            for it in self.catalog.get("items") or []:
                if it.get("id") == item_id and not it.get("img"):
                    it["img"] = ver; changed = True
                for ss in it.get("seasons") or []:
                    for ep in ss.get("episodes") or []:
                        if ep.get("id") == item_id and not ep.get("img"):
                            ep["img"] = ver; changed = True
            if changed:
                self.catalog = dict(self.catalog, time=int(time.time()))

    def _apply_perso(self, items):
        """tes genres et tes affiches passent avant tout ce qui est trouvé automatiquement"""
        titles = perso()["titles"]
        for it in items:
            o = titles.get(perso_key(it))
            if not o:
                continue
            if "genres" in o:
                it["genres"] = list(o["genres"])
                it["genres_mine"] = 1
            img = o.get("img")
            if img and os.path.isfile(img):
                self.images[it["id"]] = img
                it["img"] = "p%d" % int(os.path.getmtime(img))

    def _add_info(self, item, kind, title, year):
        inf = self.online.info(kind, title, year)
        item["desc"] = inf.get("desc", "")
        item["genres"] = inf.get("genres", [])
        item["rating"] = inf.get("rating", "")
        item["minutes"] = inf.get("minutes", 0)
        if not item.get("year") and inf.get("year"):
            item["year"] = inf["year"]

    # ---- fichier déplacé (ex : rangé dans « Animés ») : il garde le même identifiant → la progression,
    #      les téléchargements, « Ma liste » et les avis suivent, et il n'est pas annoncé comme nouveau
    def _fps(self):
        if getattr(self, "_fp", None) is None:
            try:
                with open(os.path.join(self.cache_dir, "empreintes.json"), encoding="utf-8") as f:
                    d = json.load(f)
                self._fp, self._own = d.get("fp") or {}, d.get("own") or {}
            except Exception:
                self._fp, self._own = {}, {}
            self._fp_dirty = False
        return self._fp

    def _fps_save(self):
        if getattr(self, "_fp_dirty", False):
            try:
                tmp = os.path.join(self.cache_dir, "empreintes.json.tmp")
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump({"fp": self._fp, "own": self._own}, f)
                os.replace(tmp, os.path.join(self.cache_dir, "empreintes.json"))
                self._fp_dirty = False
            except Exception:
                pass

    def _video_entry(self, prefix, path):
        st = os.stat(path)
        rel = self.rel(path).replace("\\", "/")
        vid = self.server.aliases.get(rel) or make_id(prefix, rel)
        try:
            fps = self._fps()
            fp = os.path.basename(path).lower() + "|" + str(st.st_size)
            old = fps.get(fp)
            if old and old[1] != rel and old[0] != vid and rel not in self.server.aliases:
                oldp = self._abs(old[1])
                if not oldp or not os.path.exists(oldp):                 # l'ancien fichier n'existe plus : c'est un déplacement
                    vid = old[0]
                    self.server.aliases[rel] = vid
                    self.server.save_aliases()
            if not old or old[0] != vid or old[1] != rel:
                fps[fp] = [vid, rel]
                self._fp_dirty = True
        except Exception:
            pass
        self.media[vid] = path
        e = {"size": st.st_size, "ext": os.path.splitext(path)[1].lower().lstrip("."), "added": int(st.st_mtime)}
        up = getattr(self.server, "upscaler", None)
        q = up.quality_of(rel) if up else None
        if q:
            e["q"], e["fps"] = q[0], q[1]
            if len(q) > 2 and q[2]:
                e["ac"] = str(q[2]).split(",")[0]
        return vid, e

    def _film(self, path, folder_img=None, title_from=None):
        vid, info = self._video_entry("f", path)
        title, year = clean_title(title_from or os.path.splitext(os.path.basename(path))[0])
        img = find_image_for_file(path) or folder_img
        item = {"id": vid, "type": "film", "title": title, "year": year}
        item.update(info)
        item["img"] = self._img(vid, img, path, ("film", title, year))
        item["trailer"] = self.online.trailer("film", title, year)
        item["trailers"] = self.online.trailers("film", title, year)
        self._add_info(item, "film", title, year)
        item["auto"] = not item["img"] or item["img"].startswith("auto")
        return item

    def _clip(self, path, kind):
        """une vidéo perso ou une musique : pas de recherche sur internet, juste son nom et son image"""
        vid, info = self._video_entry("v" if kind == "video" else "m", path)
        stem = os.path.splitext(os.path.basename(path))[0]
        title = tidy(stem.replace("_", " ")) or stem
        if title == title.lower():
            title = nice_case(title)
        item = {"id": vid, "type": "film", "kind": kind, "title": title, "year": "",
                "desc": "", "genres": [], "rating": "", "minutes": 0, "trailer": ""}
        item.update(info)
        item["img"] = self._img(vid, find_image_for_file(path), path)
        item["auto"] = True
        return item

    def _season_images(self, sid, seasons, first_video, trailers):
        """une affiche par saison (comme Netflix) : ton image d'abord (« Saison 2.jpg », ou une image dans le
        dossier « Saison 2 »), sinon l'affiche officielle de la saison (iTunes), gardée sur le PC"""
        exts = (".jpg", ".jpeg", ".png", ".webp")
        dirs = []
        if first_video and os.path.isfile(str(first_video)):
            d1 = os.path.dirname(first_video)
            dirs = [d1, os.path.dirname(d1)]
        web = {}
        for t in trailers:
            m = re.match(r"Saison (\d+)", t.get("t") or "")
            if m and t.get("img"):
                web[int(m.group(1))] = t["img"]
        for se in seasons:
            n = se["n"]
            pid = "%sz%d" % (sid, n)
            path = None
            pat = re.compile(r"^(?:saison|season|s)?\s*[-_ ]?\s*0*%d$" % n, re.I)      # « 1.jpg », « Saison 1.jpg », « S01.png »…
            for d in dirs:
                try:
                    names = os.listdir(d)
                except OSError:
                    continue
                for nm in names:
                    full = os.path.join(d, nm)
                    stem, ext = os.path.splitext(nm)
                    if ext.lower() in exts and pat.match(stem.strip()):
                        path = full
                        break
                    if os.path.isdir(full) and pat.match(nm.strip()):
                        try:
                            imgs = sorted(x for x in os.listdir(full) if os.path.splitext(x)[1].lower() in exts)
                        except OSError:
                            imgs = []
                        pick = [x for x in imgs if os.path.splitext(x)[0].lower() in POSTER_NAMES] or imgs
                        if pick:
                            path = os.path.join(full, pick[0])
                            break
                if path:
                    break
            if not path and n in web:
                cached = os.path.join(self.cache_dir, "saison_%s.jpg" % pid)
                if os.path.isfile(cached) and os.path.getsize(cached) > 1000:
                    path = cached
                else:
                    threading.Thread(target=self._fetch_season_img, args=(web[n], cached), daemon=True).start()
            if path:
                se["img"] = self._img(pid, path)
                se["iid"] = pid

    def _fetch_season_img(self, url, dst):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "FLIXORA"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read(6 * 1024 * 1024)
            if len(data) > 1000:
                with open(dst + ".tmp", "wb") as f:
                    f.write(data)
                os.replace(dst + ".tmp", dst)
        except Exception:
            pass

    def _episodes_from_files(self, files, default_season):
        """files: liste de chemins -> {saison: [épisodes]}"""
        seasons = {}
        for i, path in enumerate(sorted(files, key=lambda p: natural_key(os.path.basename(p)))):
            stem = os.path.splitext(os.path.basename(path))[0]
            s, e, title = parse_episode(stem, i + 1)
            s = s if s is not None else default_season
            vid, info = self._video_entry("e", path)
            ep = {"id": vid, "n": e, "title": title or ("Épisode %d" % e)}
            ep.update(info)
            ep["img"] = self._img(vid, find_image_for_file(path), path)
            seasons.setdefault(s, []).append(ep)
        return seasons

    def _abs(self, rel):
        """chemin complet d'un fichier à partir de son chemin relatif (dossier principal ou dossier en plus)"""
        try:
            for tag, root in self.extra_roots():
                if rel.startswith(tag + "/"):
                    return os.path.join(root, rel[len(tag) + 1:])
            if rel.startswith("+"):
                return None
            return os.path.join(self.folder, rel)
        except Exception:
            return None

    def _serie(self, name, seasons, img_path, key):
        sid = make_id("s", key)
        try:                                                       # série déplacée : elle garde son identifiant
            self._fps()
            first = next((e["id"] for n in sorted(seasons) for e in seasons[n]), None)
            if first:
                prev = self._own.get(first)
                if prev and prev != sid:
                    sid = prev
                elif not prev:
                    self._own[first] = sid
                    self._fp_dirty = True
        except Exception:
            pass
        title, year = clean_title(name)
        out_seasons = []
        added = 0
        for n in sorted(seasons):
            eps = sorted(seasons[n], key=lambda e: (e["n"], e["title"]))
            added = max([added] + [e["added"] for e in eps])
            out_seasons.append({"n": n, "name": "Saison %d" % n, "episodes": eps})
        first_video = None
        if out_seasons and out_seasons[0]["episodes"]:
            first_video = self.media.get(out_seasons[0]["episodes"][0]["id"])
        item = {"id": sid, "type": "serie", "title": title, "year": year,
                "seasons": out_seasons, "added": added,
                "folder": "" if key.startswith("loose/") else key.replace("\\", "/")}
        item["img"] = self._img(sid, img_path, first_video, ("serie", title, year))
        item["trailer"] = self.online.trailer("serie", title, year)
        item["trailers"] = self.online.trailers("serie", title, year)
        self._add_info(item, "serie", title, year)
        item["auto"] = not item["img"] or item["img"].startswith("auto")
        # image et vrai nom de chaque épisode (si la série est connue sur internet)
        for season in out_seasons:
            for ep in season["episodes"]:
                own = find_image_for_file(self.media.get(ep["id"], ""))
                path, name = self.online.episode(title, year, season["n"], ep["n"])
                more = self.online.episode_more(title, year, season["n"], ep["n"])
                # le vrai nom en français remplace toujours le nom tiré du fichier (« FRENCH 720p »…) ;
                # le nom anglais seulement si l'épisode n'a pas de nom
                if name:          # le vrai nom (en français s'il existe) remplace toujours le nom du fichier
                    ep["title"] = name
                if more.get("desc"):
                    ep["desc"] = more["desc"]
                if more.get("min"):
                    ep["minutes"] = more["min"]
                if path and not own:
                    self.images[ep["id"]] = path
                    ep["img"] = "net" + str(int(os.path.getmtime(path)))
        return item

    def scan(self):
        with self.lock:
            self.media, self.images = {}, {}
            folder = self.folder
            prepare_folder(folder)
            items = []
            loose_series = {}   # nom -> {saison: [chemins]}

            def collect_loose(path):
                stem = os.path.splitext(os.path.basename(path))[0]
                m = SXE.search(stem)
                if not m:
                    return False
                show = tidy(JUNK.sub("", stem[: m.start()].replace("_", " ").replace(".", " ")))
                if not show:
                    return False
                loose_series.setdefault(show, []).append(path)
                return True

            FILM_DIRS = ("films", "film", "movies")
            SERIE_DIRS = ("séries", "series", "série", "serie", "séries tv")
            # un dossier « Animés » : chaque dossier dedans est un animé (série ou film), jamais UNE grosse série
            ANIME_DIRS = ("animés", "animes", "animé", "anime", "animes japonais", "animés japonais", "mangas", "manga")
            anime_roots = []

            def videos_in(d):
                vids = []
                for r, ds, fs in os.walk(d):
                    ds[:] = [x for x in ds if not x.startswith(".")]
                    vids += [os.path.join(r, f) for f in fs if is_video(f)]
                return sorted(vids, key=natural_key)

            EXTRA = re.compile(r"(sample|trailer|bande[ ._-]?annonce|teaser|extrait|making[ ._-]?of)", re.I)

            def looks_like_film(vids, name):
                main = [v for v in vids if not EXTRA.search(os.path.basename(v))] or vids
                stems = [os.path.splitext(os.path.basename(v))[0] for v in main]
                if any(SXE.search(t) or XE.search(t) or EP.search(t) for t in stems):
                    return False
                if len(main) == 1:
                    return True
                sizes = [os.path.getsize(v) for v in main]
                if max(sizes) >= 0.7 * sum(sizes):          # un gros fichier + des petits
                    return True
                titles = {norm(clean_title(re.sub(r"\(\d+\)$", "", t).strip())[0]) for t in stems}
                if len(titles) == 1:                        # le même film en double
                    return True
                return bool(YEAR.search(" " + name + " ")) and len(main) <= 3

            def serie_folder(p, name):
                seasons = {}
                direct = [os.path.join(p, f) for f in os.listdir(p)
                          if os.path.isfile(os.path.join(p, f)) and is_video(f)]
                if direct:
                    for s_, eps in self._episodes_from_files(direct, 1).items():
                        seasons.setdefault(s_, []).extend(eps)
                subdirs = sorted([x for x in os.listdir(p)
                                  if os.path.isdir(os.path.join(p, x)) and not x.startswith(".")],
                                 key=natural_key)
                for i, sd in enumerate(subdirs):
                    vids = videos_in(os.path.join(p, sd))
                    if not vids:
                        continue
                    default = season_number(sd, i + 1)
                    for s_, eps in self._episodes_from_files(vids, default).items():
                        # le numéro du dossier "Saison X" gagne
                        seasons.setdefault(default if SEASON.search(sd) else s_, []).extend(eps)
                if seasons:
                    items.append(self._serie(name, seasons, find_image_in_folder(p), self.rel(p)))

            def clips_in(d, kind):
                for r, ds, fs in os.walk(d):
                    ds[:] = [x for x in ds if not x.startswith(".")]
                    for f in sorted(fs, key=natural_key):
                        if is_video(f) or is_audio(f):
                            items.append(self._clip(os.path.join(r, f), "music" if is_audio(f) else kind))

            def handle(p, name, hint=None):
                if name.startswith("."):
                    return
                if os.path.isdir(p) and hint is None and name.lower() in VIDEO_DIRS + MUSIC_DIRS:
                    clips_in(p, "music" if name.lower() in MUSIC_DIRS else "video")
                    return
                if os.path.isfile(p) and is_audio(name):
                    items.append(self._clip(p, "music"))     # une musique posée directement dans le dossier
                    return
                if os.path.isfile(p):
                    if not is_video(name) or collect_loose(p):
                        return
                    if hint == "serie":
                        loose_series.setdefault(clean_title(os.path.splitext(name)[0])[0], []).append(p)
                    else:
                        items.append(self._film(p))
                    return
                if not os.path.isdir(p):
                    return
                low = name.lower()
                if hint in (None, "film", "serie") and low in ANIME_DIRS:
                    anime_roots.append(os.path.abspath(p).rstrip("\\/") + os.sep)
                    for child in sorted(os.listdir(p), key=natural_key):
                        handle(os.path.join(p, child), child, "anime")
                    return
                if hint is None and low in FILM_DIRS + SERIE_DIRS:
                    sub = "film" if low in FILM_DIRS else "serie"
                    for child in sorted(os.listdir(p), key=natural_key):
                        handle(os.path.join(p, child), child, sub)
                    return
                vids = videos_in(p)
                if not vids:
                    return
                if hint != "serie" and looks_like_film(vids, name):
                    # un dossier avec une vidéo (+ éventuels extraits, doublons) = un film
                    main = max(vids, key=lambda v: os.path.getsize(v))
                    items.append(self._film(main, find_image_in_folder(p), name))
                elif hint == "film":
                    for v in vids:
                        if not collect_loose(v):
                            items.append(self._film(v, find_image_for_file(v)))
                else:
                    # un dossier avec plusieurs vidéos (ex : « Stalk ») = une série
                    serie_folder(p, name)

            for name in sorted(os.listdir(folder), key=natural_key):
                handle(os.path.join(folder, name), name)
            # dossiers en plus : s'il est débranché ou hors ligne, ses films sont juste cachés (jamais supprimés)
            for tag, root in self.extra_roots():
                try:
                    names = sorted(os.listdir(root), key=natural_key)
                except OSError:
                    continue
                for name in names:
                    try:
                        handle(os.path.join(root, name), name)
                    except OSError:
                        pass

            try:
                self._scan_links(items)
            except Exception as e:
                self.server.event("Films par lien : lecture impossible (%s)" % str(e)[:60])
            for dav, tg, files in self.server.dav.sources():
                try:
                    self._scan_dav(dav, tg, files, items)
                except Exception as e:
                    self.server.event("Site %s : lecture impossible (%s)" % (dav.get("name") or "", str(e)[:60]))

            for show, files in loose_series.items():
                seasons = self._episodes_from_files(files, 1)
                items.append(self._serie(show, seasons, None, "loose/" + show.lower()))

            # tout ce qui est rangé dans un dossier « Animés » est marqué animé (page Catalogue → Animés)
            if anime_roots:
                for it in items:
                    p = self.media.get(it["id"], "")
                    if it["type"] == "serie":
                        for ss in it.get("seasons") or []:
                            if ss.get("episodes"):
                                p = self.media.get(ss["episodes"][0]["id"], ""); break
                    ap = os.path.abspath(p) if p and not str(p).startswith(("http://", "https://")) else ""
                    if ap and any(ap.startswith(r) for r in anime_roots):
                        it["anime"] = 1

            # le même film en plusieurs exemplaires (même titre exact et même année) : un seul dans l'appli.
            # Rien n'est JAMAIS déplacé ni supprimé : les autres exemplaires restent dans ton dossier.
            # (Plus de rapprochement « presque pareil » : « C'est quoi cette mamie » ≠ « C'est quoi cette famille ».)
            best = {}
            for it in items:
                if it["type"] != "film" or it.get("kind"):
                    continue
                k = (re.sub(r"\s+(?:1|i|one|partie 1|part 1)$", "", norm(it["title"])), it.get("year") or 0)
                cur = best.get(k)
                if cur is None:
                    best[k] = it
                    continue
                def score(x):
                    p = self.media.get(x["id"], "")
                    local = 0 if p.startswith(("http://", "https://")) else 1   # PC / clé USB avant Koofr, liens…
                    return (local, 1 if COPY_TAG.search(os.path.splitext(os.path.basename(p))[0]) else 0, x.get("size", 0))
                best[k] = it if score(it) > score(cur) else cur
            keep = set(id(v) for v in best.values())
            items = [it for it in items if it["type"] != "film" or it.get("kind") or id(it) in keep]
            # même titre, mais un exemplaire sans année (« Jumanji » et « Jumanji (2017) ») : on garde celui avec l'année
            with_year = {re.sub(r"\s+(?:1|i|one|partie 1|part 1)$", "", norm(it["title"])) for it in items
                         if it["type"] == "film" and not it.get("kind") and it.get("year")}
            items = [it for it in items if it["type"] != "film" or it.get("kind") or it.get("year")
                     or re.sub(r"\s+(?:1|i|one|partie 1|part 1)$", "", norm(it["title"])) not in with_year]

            items.sort(key=lambda it: it.get("added", 0), reverse=True)
            if not getattr(self, "_wake", None):
                self._wake = wake_info()
            try:
                intro = self.server.intros

                def marks(e):
                    p_ = self.media.get(e.get("id"))
                    if not p_ or p_.startswith(("http://", "https://")):
                        return
                    iv = intro.intro_of(p_)
                    if iv:
                        e["intro"] = iv
                    ov = intro.outro_of(p_)
                    if ov:
                        e["outro"] = ov
                for it in items:
                    for se in it.get("seasons") or []:
                        for e in se.get("episodes") or []:
                            marks(e)
                    if it.get("type") == "film":
                        marks(it)
                        for v_ in it.get("videos") or []:
                            marks(v_)
            except Exception:
                pass
            self._apply_perso(items)
            try:
                self.server.extraits.apply(items)
            except Exception:
                pass
            self.all_items = items
            items = [it for it in items if it.get("id") not in self.hidden()]
            self.local_items = items
            self._fps_save()
            self.catalog = {"app": APP_NAME, "name": socket.gethostname(), "hosts": all_hosts(),
                            "wake": self._wake, "relay": self.server.cfg.get("relay", ""),
                            "tickets": self.server.cfg.get("tickets_cmd"),
                            "time": int(time.time()), "items": items + self.peer_items()}
            return self.catalog

    def hidden(self):
        """titres que le propriétaire a retirés de FLIXORA (les fichiers ne sont jamais touchés)"""
        return self.server.cfg.get("hidden_ids") or {}

    def peer_items(self):
        """films des autres serveurs, sans ceux qu'on a déjà ici ni ceux retirés"""
        mine = {perso_key(it) for it in getattr(self, "local_items", None) or []}
        hid = self.hidden()
        return [it for it in self.server.peers.items() if it.get("id") not in hid and perso_key(it) not in mine]

    def source_of(self, it):
        """où se trouve un titre : (étiquette, chemin) — pour le retrouver"""
        vid = it.get("id")
        if it.get("type") == "serie":
            for se in it.get("seasons") or []:
                for e in se.get("episodes") or []:
                    vid = e.get("id")
                    break
                break
        p = self.media.get(vid) or ""
        if not p:
            return ("Autre serveur FLIXORA" if it.get("peer") or it.get("srv") else "Introuvable"), ""
        if p.startswith(("http://", "https://")):
            return "Lien ou site en ligne (Stockage)", p
        for tag, root in self.extra_roots():
            r = os.path.abspath(root)
            if os.path.abspath(p).startswith(r.rstrip("\\/") + os.sep):
                return "Clé USB / disque en plus", p
        if os.path.abspath(p).startswith(os.path.abspath(self.cache_dir)):
            return "Copie faite par FLIXORA", p
        return "Dossier FLIXORA du PC", p

    def _scan_links(self, items):
        """films et épisodes ajoutés par un lien"""
        series = {}
        for x in self.server.links.list():
            url, total = x.get("direct") or x["url"], x.get("size") or 0
            title_raw = x.get("title") or x.get("name") or "Film"
            m = SXE.search(title_raw)
            if not hasattr(self, "url_vids"):
                self.url_vids, self.url_size = {}, {}
            if m:
                show = tidy(JUNK.sub("", title_raw[: m.start()].replace("_", " ").replace(".", " "))) or "Série"
                series.setdefault(show, []).append((x, url, total, title_raw))
                continue
            vid = make_id("f", "lien/" + x["url"])
            self.media[vid] = url
            self.url_vids[url], self.url_size[url] = vid, total
            title, year = clean_title(os.path.splitext(title_raw)[0] if title_raw.lower().endswith(tuple(VIDEO_EXT)) else title_raw)
            it = {"id": vid, "type": "film", "title": title, "year": year, "size": total,
                  "ext": os.path.splitext(x.get("name") or "")[1].lower().lstrip(".") or "mp4", "added": x.get("added", 0)}
            it["img"] = self._img(vid, None, ff_source(url), ("film", title, year))
            it["trailer"] = self.online.trailer("film", title, year)
            it["trailers"] = self.online.trailers("film", title, year)
            self._add_info(it, "film", title, year)
            it["auto"] = not it["img"] or it["img"].startswith("auto")
            items.append(it)
        for show, eps in series.items():
            seasons = {}
            for i, (x, url, total, title_raw) in enumerate(sorted(eps, key=lambda e: natural_key(e[3]))):
                s_, e, et = parse_episode(os.path.splitext(title_raw)[0], i + 1)
                vid = make_id("e", "lien/" + x["url"])
                self.media[vid] = url
                self.url_vids[url], self.url_size[url] = vid, total
                ep = {"id": vid, "n": e, "title": et or ("Épisode %d" % e), "size": total, "ext": "mp4", "added": x.get("added", 0)}
                ep["img"] = self._img(vid, None, ff_source(url), None)
                seasons.setdefault(s_ or 1, []).append(ep)
            sid = make_id("s", "lien/" + show.lower())
            title, year = clean_title(show)
            out = [{"n": n, "name": "Saison %d" % n, "episodes": sorted(seasons[n], key=lambda e: e["n"])} for n in sorted(seasons)]
            it = {"id": sid, "type": "serie", "title": title, "year": year, "seasons": out, "folder": "",
                  "added": max([0] + [e["added"] for se in out for e in se["episodes"]])}
            first = out[0]["episodes"][0]["id"] if out and out[0]["episodes"] else None
            it["img"] = self._img(sid, None, ff_source(self.media.get(first)) if first else None, ("serie", title, year))
            it["trailer"] = self.online.trailer("serie", title, year)
            it["trailers"] = self.online.trailers("serie", title, year)
            self._add_info(it, "serie", title, year)
            it["auto"] = not it["img"] or it["img"].startswith("auto")
            items.append(it)

    def _dav_entry(self, prefix, d, tg, rel, size, t):
        vid = make_id(prefix, tg + "/" + rel)
        self.media[vid] = self.server.dav.file_url(d, rel)
        if not hasattr(self, "url_vids"):
            self.url_vids = {}
        self.url_vids[self.media[vid]] = vid
        if not hasattr(self, "url_size"):
            self.url_size = {}
        self.url_size[self.media[vid]] = size
        if not hasattr(self, "url_mtime"):
            self.url_mtime = {}
        self.url_mtime[self.media[vid]] = t or 0
        return vid, {"size": size, "ext": os.path.splitext(rel)[1].lower().lstrip("."), "added": t or 0}

    def _scan_dav(self, d, tg, files, items):
        """fichiers d'un site WebDAV → films et séries (mêmes règles que le dossier du PC, version simple)"""
        imgs = {f[0].lower(): f[0] for f in files if not is_video(f[0]) and not is_audio(f[0])}

        def dav_img(rel_dir, stem=None, any_name=False):
            for n in ([stem] if stem else []) + POSTER_NAMES:
                for ext in (".jpg", ".jpeg", ".png", ".webp"):
                    k = ((rel_dir + "/") if rel_dir else "") + n + ext
                    if k.lower() in imgs:
                        return imgs[k.lower()]
            if any_name and rel_dir:
                # dossier d'un film ou d'une série : n'importe quelle image posée dedans = l'affiche
                pre = rel_dir.lower() + "/"
                inside = sorted(v for k, v in imgs.items() if k.startswith(pre) and "/" not in k[len(pre):])
                if inside:
                    return inside[0]
            return None

        def put_img(item_id, rel_img, video_url, online):
            if rel_img:
                local = os.path.join(self.cache_dir, "dav_" + item_id + "_" + hashlib.sha1(rel_img.encode("utf-8")).hexdigest()[:6]
                                     + os.path.splitext(rel_img)[1].lower())
                if not os.path.isfile(local):
                    try:
                        sp = urllib.parse.urlsplit(self.server.dav.file_url(d, rel_img, False))
                        req = urllib.request.Request(urllib.parse.urlunsplit(sp), headers={
                            "Authorization": DavSites._auth(d.get("user", ""), d.get("pwd", ""))})
                        with urllib.request.urlopen(req, timeout=20) as r:
                            data = r.read(8 * 1024 * 1024)
                        with open(local, "wb") as fh:
                            fh.write(data)
                    except Exception:
                        local = None
                return self._img(item_id, local, video_url, online)
            return self._img(item_id, None, video_url, online)

        groups, loose = {}, []
        for rel, size, t in files:
            name = rel.rsplit("/", 1)[-1]
            if not is_video(name) or size < 1024 * 1024:      # fichier vide ou envoi pas fini : ignoré
                continue
            parts = rel.split("/")
            hint = None
            if len(parts) > 1 and parts[0].lower() in ("films", "film", "movies"):
                hint, parts = "film", parts[1:]
            elif len(parts) > 1 and parts[0].lower() in ("séries", "series", "série", "serie", "séries tv"):
                hint, parts = "serie", parts[1:]
            if len(parts) == 1:
                loose.append((rel, size, t, hint))
            else:
                groups.setdefault((hint, rel[: len(rel) - len("/".join(parts))] + parts[0]), []).append((rel, size, t))

        def add_film(rel, size, t, title_from=None, img_dir=None):
            vid, info = self._dav_entry("f", d, tg, rel, size, t)
            stem = os.path.splitext(rel.rsplit("/", 1)[-1])[0]
            title, year = clean_title(title_from or stem)
            it = {"id": vid, "type": "film", "title": title, "year": year}
            it.update(info)
            rdir = rel.rsplit("/", 1)[0] if "/" in rel else ""
            it["img"] = put_img(vid, dav_img(rdir, stem) or (dav_img(img_dir, any_name=True) if img_dir else None),
                                self.media[vid], ("film", title, year))
            it["trailer"] = self.online.trailer("film", title, year)
            it["trailers"] = self.online.trailers("film", title, year)
            self._add_info(it, "film", title, year)
            it["auto"] = not it["img"] or it["img"].startswith("auto")
            items.append(it)

        def add_serie(name, key, eps_files, img_dir):
            seasons = {}
            for i, (rel, size, t) in enumerate(sorted(eps_files, key=lambda f: natural_key(f[0]))):
                stem = os.path.splitext(rel.rsplit("/", 1)[-1])[0]
                s_, e, title = parse_episode(stem, i + 1)
                if s_ is None:
                    parent = rel.rsplit("/", 2)[-2] if rel.count("/") >= 2 else ""
                    s_ = season_number(parent, 1) if SEASON.search(parent or "") else 1
                vid, info = self._dav_entry("e", d, tg, rel, size, t)
                ep = {"id": vid, "n": e, "title": title or ("Épisode %d" % e)}
                ep.update(info)
                ep["img"] = put_img(vid, None, self.media[vid], None)
                seasons.setdefault(s_, []).append(ep)
            sid = make_id("s", tg + "/" + key)
            title, year = clean_title(name)
            out = []
            for n in sorted(seasons):
                out.append({"n": n, "name": "Saison %d" % n, "episodes": sorted(seasons[n], key=lambda e: (e["n"], e["title"]))})
            first = out[0]["episodes"][0]["id"] if out and out[0]["episodes"] else None
            it = {"id": sid, "type": "serie", "title": title, "year": year, "seasons": out,
                  "added": max([0] + [e["added"] for se in out for e in se["episodes"]]), "folder": ""}
            it["img"] = put_img(sid, dav_img(img_dir, any_name=True) if img_dir else None, self.media.get(first), ("serie", title, year))
            it["trailer"] = self.online.trailer("serie", title, year)
            it["trailers"] = self.online.trailers("serie", title, year)
            self._add_info(it, "serie", title, year)
            it["auto"] = not it["img"] or it["img"].startswith("auto")
            items.append(it)

        loose_series = {}
        for rel, size, t, hint in loose:
            stem = os.path.splitext(rel.rsplit("/", 1)[-1])[0]
            m = SXE.search(stem)
            show = tidy(JUNK.sub("", stem[: m.start()].replace("_", " ").replace(".", " "))) if m else ""
            if show or hint == "serie":
                loose_series.setdefault(show or clean_title(stem)[0], []).append((rel, size, t))
            else:
                add_film(rel, size, t)
        for show, eps in loose_series.items():
            add_serie(show, "loose/" + show.lower(), eps, None)

        for (hint, top), vids in groups.items():
            name = top.rsplit("/", 1)[-1]
            main = [v for v in vids if not re.search(r"(sample|trailer|bande[ ._-]?annonce|teaser|extrait)", v[0], re.I)] or vids
            stems = [os.path.splitext(v[0].rsplit("/", 1)[-1])[0] for v in main]
            episodic = any(SXE.search(x) or XE.search(x) or EP.search(x) for x in stems)
            if hint == "serie" or (episodic and hint != "film") or (len(main) > 1 and hint != "film" and
                                                                     max(v[1] for v in main) < 0.7 * sum(v[1] for v in main)):
                add_serie(name, top, main, top)
            elif hint == "film" and len(main) > 1 and max(v[1] for v in main) < 0.7 * sum(v[1] for v in main):
                for v in main:
                    add_film(*v)
            else:
                big = max(main, key=lambda v: v[1])
                add_film(big[0], big[1], big[2], name, top)

    def merge_peers(self):
        """les films des autres serveurs ont changé : on refait le catalogue sans relire le disque"""
        with self.lock:
            if self.catalog.get("items") is not None and hasattr(self, "local_items"):
                self.catalog = dict(self.catalog, items=self.local_items + self.peer_items(), time=int(time.time()))

    def _trash_dups(self, paths):
        """désactivé : FLIXORA ne met plus jamais de fichier à la Corbeille"""
        return

    def stats(self):
        items = self.catalog["items"]
        films = sum(1 for i in items if i["type"] == "film" and not i.get("kind") and not i.get("anime"))
        series = [i for i in items if i["type"] == "serie"]
        eps = sum(len(s["episodes"]) for i in series for s in i["seasons"])
        animes = sum(1 for i in items if i.get("anime"))
        return films, sum(1 for i in series if not i.get("anime")), eps, animes


# ----------------------------------------------------------------- serveur HTTP
_BARS = {}
_BARS_FILE = None


def _bars_file():
    return os.path.join(os.path.dirname(os.path.abspath(CONFIG_FILE)), "flixora_bandes.json")


def _bars_load():
    global _BARS_FILE
    if _BARS_FILE is None:
        _BARS_FILE = _bars_file()
        try:
            with open(_BARS_FILE, "r", encoding="utf-8") as f:
                _BARS.update(json.load(f))
        except Exception:
            pass


def ff_source(p):
    """film rangé sur un site de stockage : ffmpeg le lit à travers le relais de FLIXORA Server
    (connexion, redirections et avance rapide gérées), jamais directement sur le site."""
    if not p or not p.startswith(("http://", "https://")) or p.startswith("http://127.0.0.1:"):
        return p
    app = Handler.app
    try:
        vid = app.library.url_vids.get(p)
        if vid:
            return "http://127.0.0.1:%d/media/%s?c=%s" % (PORT, vid, urllib.parse.quote(str(app.cfg.get("code", ""))))
    except Exception:
        pass
    return p


def detect_bars(path):
    """mesure les bandes noires (haut, bas, gauche, droite, en part de l'image) avec ffmpeg cropdetect, à 3 moments du film"""
    try:
        key = "v2|%s|%d" % (path, os.path.getsize(path))       # v2 : anciennes mesures (fausses la nuit) oubliées
    except OSError:
        return {"t": 0, "b": 0, "l": 0, "r": 0}
    _bars_load()
    if key in _BARS:
        return _BARS[key]
    ff = find_tool("ffmpeg")
    out = {"t": 0, "b": 0, "l": 0, "r": 0}
    if not ff:
        return out
    best, size, seen = None, None, []
    dur = 0
    try:
        fp = find_tool("ffprobe")
        if fp:
            dur = float(subprocess.run([fp, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", ff_source(path)],
                                       capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW).stdout.strip() or 0)
    except Exception:
        dur = 0
    # 8 moments répartis dans tout le film/épisode : une scène de nuit ne doit pas faire croire à des bandes noires
    points = ["%.0f" % (dur * f) for f in (0.08, 0.18, 0.3, 0.42, 0.55, 0.67, 0.78, 0.88)] if dur > 120 else ["15", "60", "120"]
    for t in points:
        try:
            r = subprocess.run([ff, "-hide_banner", "-ss", t, "-i", ff_source(path), "-t", "3", "-map", "0:v:0",
                                "-vf", "cropdetect=limit=20:round=2:reset=0", "-f", "null", "-"],
                               capture_output=True, text=True, errors="ignore", timeout=40, creationflags=NO_WINDOW)
        except Exception:
            continue
        m = re.search(r"Stream #.*Video:.*?(\d{3,5})x(\d{3,5})", r.stderr)
        if m:
            size = (int(m.group(1)), int(m.group(2)))
        crops = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r.stderr)
        if not crops:
            continue
        w, h, x, y = map(int, crops[-1])
        seen.append((w, h))
        if best is None or w * h > best[0] * best[1]:       # la plus grande image vue (une scène sombre trompe)
            best = (w, h, x, y)
    # les bandes doivent être là presque partout (au moins 5 moments sur 8, toujours de la même taille)
    if best and len(seen) >= 3:
        same = sum(1 for w, h in seen if abs(w - best[0]) <= 4 and abs(h - best[1]) <= 4)
        if same < max(3, int(len(seen) * 0.6 + 0.5)):
            best = None
    if best and size and size[0] > 0 and size[1] > 0:
        W, H = size
        w, h, x, y = best
        t, b = y / H, (H - y - h) / H
        l, r_ = x / W, (W - x - w) / W
        # bandes symétriques seulement, et au moins 2 % (sinon ce n'est pas une vraie bande)
        out = {"t": round(min(t, b), 4) if abs(t - b) < 0.03 and min(t, b) >= 0.02 else 0,
               "b": round(min(t, b), 4) if abs(t - b) < 0.03 and min(t, b) >= 0.02 else 0,
               "l": round(min(l, r_), 4) if abs(l - r_) < 0.03 and min(l, r_) >= 0.02 else 0,
               "r": round(min(l, r_), 4) if abs(l - r_) < 0.03 and min(l, r_) >= 0.02 else 0}
    _BARS[key] = out
    try:
        tmp = _BARS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(dict(_BARS), f)
        os.replace(tmp, _BARS_FILE)
    except Exception:
        pass
    return out


def discord_profile(token):
    """profil Discord public (même format que l'appli téléphone) ; FLIXORA ne voit jamais le mot de passe"""
    import base64

    def get(url, auth=True):
        h = {"User-Agent": "FLIXORA"}
        if auth:
            h["Authorization"] = "Bearer " + token
        with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=15) as r:
            return r.read()
    u = json.loads(get("https://discord.com/api/users/@me").decode("utf-8"))
    uid, av, bh = u.get("id", ""), u.get("avatar") or "", u.get("banner") or ""
    name = u.get("global_name") or u.get("username") or "Discord"

    def img(kind, h, size):
        if not h:
            return ""
        try:
            anim = h.startswith("a_")
            data = get("https://cdn.discordapp.com/%s/%s/%s.%s?size=%d" % (kind, uid, h, "gif" if anim else "png", size), False)
            return "data:image/%s;base64,%s" % ("gif" if anim else "png", base64.b64encode(data).decode())
        except Exception:
            return ""
    deco = ""
    dd = u.get("avatar_decoration_data") or {}
    if dd.get("asset"):
        try:
            data = get("https://cdn.discordapp.com/avatar-decoration-presets/%s.png?size=240&passthrough=true" % dd["asset"], False)
            deco = "data:image/png;base64," + base64.b64encode(data).decode()
        except Exception:
            pass
    accent = u.get("accent_color") if u.get("accent_color") is not None else u.get("banner_color")
    color = ("#%06x" % (accent & 0xFFFFFF)) if isinstance(accent, int) else (accent or "")
    return {"id": uid, "name": name, "avatar": img("avatars", av, 256), "banner": img("banners", bh, 600),
            "color": color, "deco": deco, "user": u.get("username", "")}


# ---------------------------------------------------------------- profil Discord de chaque compte (pour le .exe et le site)
_DPROF = {"data": None, "lock": threading.Lock()}


def _dprof_file():
    return os.path.join(BASE, "flixora_profils_discord.json")


def _dprof_all():
    if _DPROF["data"] is None:
        try:
            with open(_dprof_file(), "r", encoding="utf-8") as f:
                _DPROF["data"] = json.load(f)
        except Exception:
            _DPROF["data"] = {}
    return _DPROF["data"]


def dprof_clean(pr, acc):
    """garde seulement des liens d'images Discord et une couleur : rien d'autre ne passe"""
    if not isinstance(pr, dict) or str(pr.get("id", "")) != str(acc):
        return None

    def url(u):
        u = str(u or "")
        return u if re.match(r"^https://(cdn|media)\.discordapp\.(com|net)/[A-Za-z0-9_./?=&-]{1,300}$", u) else ""
    col = str(pr.get("color") or "")
    return {"id": str(acc), "name": str(pr.get("name") or "")[:40], "user": re.sub(r"[^A-Za-z0-9_.]", "", str(pr.get("user") or ""))[:32],
            "avatar": url(pr.get("avatar")), "banner": url(pr.get("banner")), "deco": url(pr.get("deco")),
            "color": col if re.match(r"^#[0-9a-fA-F]{6}$", col) else "", "t": int(time.time())}


def dprof_set(acc, pr):
    pr = dprof_clean(pr, acc)
    if not pr:
        return False
    with _DPROF["lock"]:
        d = _dprof_all()
        d[str(acc)] = pr
        try:
            tmp = _dprof_file() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, _dprof_file())
        except Exception:
            pass
    return True


def dprof_fetch(acc, bot_token):
    """le bot FLIXORA demande à Discord la photo, la bannière, la déco et la couleur de ce compte"""
    if not bot_token or not re.match(r"^\d{5,25}$", str(acc)):
        return None
    try:
        req = urllib.request.Request("https://discord.com/api/v10/users/" + str(acc),
                                     headers={"Authorization": "Bot " + bot_token, "User-Agent": "FLIXORA (privé, 1.0)"})
        with urllib.request.urlopen(req, timeout=6) as r:
            u = json.loads(r.read().decode("utf-8"))
    except Exception:
        return None
    cdn = "https://cdn.discordapp.com/"

    def img(kind, h, size):
        return (cdn + "%s/%s/%s.%s?size=%d" % (kind, acc, h, "gif" if h.startswith("a_") else "png", size)) if h else ""
    dd = u.get("avatar_decoration_data") or {}
    accent = u.get("accent_color") if u.get("accent_color") is not None else u.get("banner_color")
    color = ("#%06x" % (accent & 0xFFFFFF)) if isinstance(accent, int) else (accent or "")
    pr = {"id": str(acc), "name": u.get("global_name") or u.get("username") or "", "user": u.get("username", ""),
          "avatar": img("avatars", u.get("avatar") or "", 256), "banner": img("banners", u.get("banner") or "", 600),
          "deco": (cdn + "avatar-decoration-presets/%s.png?size=240&passthrough=true" % dd["asset"]) if dd.get("asset") else "",
          "color": color}
    dprof_set(acc, pr)
    return dprof_clean(pr, acc)


def dprof_get(acc, bot_token=""):
    """profil gardé ; redemandé à Discord en fond s'il a plus de 6 h (photo changée…)"""
    pr = _dprof_all().get(str(acc))
    if not pr:
        return dprof_fetch(acc, bot_token)
    if time.time() - pr.get("t", 0) > 6 * 3600 and bot_token:
        threading.Thread(target=dprof_fetch, args=(acc, bot_token), daemon=True).start()
    return pr


_FAILS = {}          # adresse → [nombre d'essais ratés, depuis quand]
_FAILS_LOCK = threading.Lock()


# ---------------------------------------------------------------- mode jeu
# Un jeu en ligne est lancé sur le PC : les films regardés par Internet sont envoyés moins vite,
# pour que la connexion ne soit pas remplie (sinon le ping monte dans Fortnite & co). Le Wi-Fi de la maison n'est pas freiné.
GAMES = ("fortniteclient-win64-shipping.exe", "valorant-win64-shipping.exe", "cs2.exe", "csgo.exe", "r5apex.exe", "r5apex_dx12.exe",
         "rocketleague.exe", "cod.exe", "modernwarfare.exe", "blackops6.exe", "gta5.exe", "gta5_enhanced.exe", "league of legends.exe",
         "overwatch.exe", "rainbowsix.exe", "rainbowsix_vulkan.exe", "fc25.exe", "fc26.exe", "eafc25.exe", "eafc26.exe", "dota2.exe",
         "pubg-win64-shipping.exe", "tslgame.exe", "thefinals.exe", "destiny2.exe", "rustclient.exe", "minecraft.exe", "javaw.exe",
         "robloxplayerbeta.exe", "marvelrivals-win64-shipping.exe", "deltaforce-win64-shipping.exe", "warzone.exe")
GAME = {"on": False, "name": ""}
GAME_RATE = 6 * 1000 * 1000 // 8          # 6 Mb/s par film quand un jeu tourne : assez pour un film en 1080p sur téléphone


def game_watch_loop(log=None):
    if not IS_WIN:
        return
    while True:
        found = ""
        try:
            out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=20,
                                 creationflags=NO_WINDOW).stdout or ""
            for line in out.splitlines():
                n = line.split('","')[0].strip('"').lower()
                if n in GAMES:
                    found = n
                    break
        except Exception:
            pass
        if bool(found) != GAME["on"]:
            GAME["on"], GAME["name"] = bool(found), found
            if log:
                log(("Mode jeu : %s lancé, les films regardés par Internet vont moins vite pour garder ton ping bas." % found.replace(".exe", ""))
                    if found else "Mode jeu terminé : films à pleine vitesse.")
        time.sleep(10)


# ----------------------------------------------------------------- ta connexion : jamais toute prise
# Les films regardés par Internet (4G, 5G, autre Wi-Fi) passent par l'ENVOI de ta box. FLIXORA en prend au plus
# une part (70 % de ta vitesse d'envoi mesurée, ou ce que tu choisis), partagée à tour de rôle entre tous ceux qui
# regardent : personne ne prend tout, et il te reste toujours de la place pour toi (jeux, appels, vidéos).
NET = {"lock": threading.Lock(), "next": 0.0, "cfg": None}


def net_far(handler):
    """vrai si la personne regarde par Internet (tunnel Cloudflare / Funnel, ou Tailscale) : pas sur ton Wi-Fi"""
    if getattr(handler, "public", False):
        return True
    ip = handler.client_address[0] if handler.client_address else ""
    try:
        a = [int(x) for x in ip.split(".")]
        return len(a) == 4 and a[0] == 100 and 64 <= a[1] <= 127       # Tailscale (100.64.0.0/10)
    except ValueError:
        return False


def net_cap():
    """octets par seconde que FLIXORA peut envoyer par Internet au total (0 = pas de limite)"""
    cfg = NET["cfg"] or {}
    m = cfg.get("net_cap", 0)          # 0 = automatique, -1 = aucune limite, sinon Mb/s choisis
    try:
        m = float(m)
    except (TypeError, ValueError):
        m = 0
    if m < 0:
        return 0
    if m == 0:
        up = float(cfg.get("up_mbps") or 0)
        if up <= 0:
            return 0                   # pas encore mesuré : pas de limite (la mesure se fait toute seule)
        m = max(4.0, up * float(cfg.get("net_share", 70)) / 100.0)
    return int(m * 1000 * 1000 / 8)


def net_wait(n):
    """réserve le passage de n octets dans la part de connexion de FLIXORA (chacun son tour)"""
    cap = net_cap()
    if cap <= 0:
        return
    with NET["lock"]:
        now = time.time()
        start = max(now - 0.25, NET["next"])           # petit élan permis : le film démarre vite
        NET["next"] = start + n / float(cap)
    if start > now:
        time.sleep(min(start - now, 5))


def measure_upload(log=None):
    """mesure la vitesse d'envoi de ta box (serveur de test de Cloudflare), en Mb/s ; 0 si impossible"""
    import urllib.request
    import ssl
    best = 0.0
    for size in (4 * 1000 * 1000, 16 * 1000 * 1000):
        data = os.urandom(size)
        try:
            req = urllib.request.Request("https://speed.cloudflare.com/__up", data=data, method="POST",
                                         headers={"Content-Type": "application/octet-stream", "User-Agent": "FLIXORA"})
            t0 = time.time()
            urllib.request.urlopen(req, timeout=60, context=ssl.create_default_context()).read()
            dt = time.time() - t0
            if dt > 0:
                best = max(best, size * 8 / dt / 1e6)
            if dt > 6:
                break                  # connexion lente : pas besoin du gros test
        except Exception as e:
            if log and not best:
                log("Mesure de ta connexion impossible pour l'instant (%s)" % str(e)[:60])
            break
    return round(best, 1)


def net_measure_loop(server):
    """mesure l'envoi de ta box au démarrage puis chaque jour, quand personne ne regarde et sans jeu lancé"""
    time.sleep(90)
    while True:
        cfg = server.cfg
        old = float(cfg.get("up_mbps") or 0)
        due = time.time() - float(cfg.get("up_t") or 0) > (20 * 3600 if old else 600)
        idle = time.time() - getattr(server, "last_stream", 0) > 300 and not GAME["on"]
        if due and idle and cfg.get("net_cap", 0) == 0:
            up = measure_upload(server.event)
            if up > 0:
                cfg["up_mbps"] = up if not old else round(max(up, old * 0.8), 1)     # une mauvaise mesure ne fait pas tout chuter
                cfg["up_t"] = time.time()
                save_config(cfg)
                server.event("Ta connexion envoie environ %.0f Mb/s : FLIXORA en utilise au plus %.0f Mb/s pour ceux qui regardent de loin."
                             % (cfg["up_mbps"], net_cap() * 8 / 1e6))
        time.sleep(600)


def container_bad(path):
    """AVI, WMV, FLV, MPG, VOB, M2TS… : ni les navigateurs ni beaucoup de téléphones ne les ouvrent"""
    return bool(path) and not str(path).startswith(("http://", "https://")) and os.path.splitext(str(path))[1].lower() not in WEB_EXT


def video_needs_fix(info, path=None):
    """vidéo que beaucoup de téléphones lisent mal (image figée, son qui continue) : vieux enregistrements télé
    entrelacés, MPEG-2, vieux DivX/Xvid, WMV, vidéos 10 bits… ou une boîte (AVI, WMV…) que le site ne sait pas ouvrir"""
    if path and container_bad(path):
        return True
    if not info or not info.get("codec"):
        return False
    if info.get("codec") not in ("h264", "hevc", "vp9", "av1"):
        return True
    if (info.get("pix") or "yuv420p") not in ("yuv420p", "yuvj420p"):
        return True
    return info.get("fo") in ("tt", "bb", "tb", "bt")


_PROBE_CACHE = {}


def probe_cached(up, ffprobe, path):
    try:
        st = os.stat(path)
        k = (path, st.st_size, int(st.st_mtime))
    except OSError:
        return {}
    if k not in _PROBE_CACHE:
        try:
            _PROBE_CACHE[k] = up.probe(ffprobe, path)
        except Exception:
            _PROBE_CACHE[k] = {}
    return _PROBE_CACHE[k]


class LightMaker:
    """
    Versions légères pour la 4G / 5G : chaque film ou épisode trop lourd reçoit une copie 1080p à ~2,5 Mb/s
    (au lieu de 8 à 40 Mb/s). Ceux qui regardent de loin la reçoivent toute seule : ça démarre plus vite,
    ça coupe moins, et ça prend 3 à 10 fois moins de ta connexion. Sur ton Wi-Fi, c'est toujours l'original.
    Fabriquées quand personne ne regarde et qu'aucun jeu ne tourne, en tâche de fond (priorité basse).
    Ton film d'origine n'est jamais touché.
    """
    RATE = "2500k"      # 1080p à ~2,5 Mb/s : ~5 personnes de loin avec une box qui envoie 20 Mb/s
    MIN_FREE = 40 * 1024 ** 3       # on garde toujours 40 Go libres sur le disque

    def __init__(self, server):
        self.server = server
        self.proc = None
        self.status = ""
        self.lock = threading.Lock()
        self.data = self._load()
        threading.Thread(target=self._clean_big, daemon=True).start()
        threading.Thread(target=self._loop, daemon=True).start()

    def _clean_big(self):
        """versions 4G plus grosses que l'original (faites avant la correction) : supprimées"""
        time.sleep(20)
        lib = self.server.library
        changed = False
        for vid, d in list(self.data.items()):
            src = lib.media.get(vid) or ""
            try:
                if not d.get("fix") and not d.get("remux") and d.get("path") and os.path.isfile(d["path"]) and os.path.isfile(src) and os.path.getsize(d["path"]) > os.path.getsize(src) * 0.8:
                    try:
                        os.remove(d["path"])
                    except OSError:
                        continue          # en lecture : réessayé au prochain démarrage
                    self.data[vid] = {"src": d.get("src"), "skip": 1}
                    changed = True
            except OSError:
                pass
        if changed:
            self._save()

    @property
    def on(self):
        return self.server.cfg.get("leger", True)

    def dir(self):
        d = os.path.join(self.server.library.cache_dir, "leger")
        os.makedirs(d, exist_ok=True)
        return d

    def _load(self):
        try:
            with open(os.path.join(self.dir(), "leger.json"), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save(self):
        try:
            tmp = os.path.join(self.dir(), "leger.json.tmp")
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f)
            os.replace(tmp, os.path.join(self.dir(), "leger.json"))
        except Exception:
            pass

    @staticmethod
    def _key(path):
        st = os.stat(path)
        return "%d|%d" % (st.st_size, int(st.st_mtime))

    def file(self, vid, src):
        """copie légère prête pour cette vidéo (et toujours à jour), sinon None"""
        d = self.data.get(vid)
        if not d or d.get("skip") or not os.path.isfile(d.get("path", "")):
            return None
        try:
            if d.get("src") != self._key(src):
                return None
        except OSError:
            return None
        return d["path"]

    def is_fix(self, vid):
        return bool((self.data.get(vid) or {}).get("fix"))

    def count(self):
        return sum(1 for d in self.data.values() if not d.get("skip") and os.path.isfile(d.get("path", "")))

    def _busy(self):
        if GAME["on"]:
            return True
        if getattr(self, "_fixing", False):
            return False                 # copie réparée d'une vidéo qu'on essaie de regarder : on continue
        return time.time() - getattr(self.server, "last_stream", 0) < 120

    def _loop(self):
        for _ in range(18):              # 3 min au démarrage, sauf si quelqu'un bute sur une vidéo illisible
            if getattr(self, "_wake", False):
                break
            time.sleep(10)
        self._wake = False
        while True:
            try:
                if self.on and not GAME["on"]:
                    self._pass_fix()          # d'abord les vidéos illisibles qu'on vient d'essayer de regarder
                if self.on and not self._busy():
                    self._pass()
            except Exception as e:
                self.server.event("Versions 4G : erreur (%s)" % str(e)[:80])
            self.status = ""
            for _ in range(30):              # toutes les 5 min, ou tout de suite si quelqu'un bute sur une vidéo illisible
                if getattr(self, "_wake", False):
                    break
                time.sleep(10)
            self._wake = False

    def want_fix(self, vid, force=False):
        """appelé quand quelqu'un lance une vidéo illisible sur téléphone : la réparer en priorité"""
        self._want = getattr(self, "_want", set())
        if force:
            self._force = getattr(self, "_force", set()) | {vid}
        if vid not in self._want:
            self._want.add(vid)
            self._wake = True

    def _pass_fix(self):
        want = list(getattr(self, "_want", set()))
        if not want:
            return
        ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        if not ffmpeg or not ffprobe or not self.server.upscaler:
            return
        for vid in want:
            path = self.server.library.media.get(vid) or ""
            self._want.discard(vid)
            if not os.path.isfile(path) or self.file(vid, path):
                continue
            info = probe_cached(self.server.upscaler, ffprobe, path)
            if not video_needs_fix(info, path) and vid not in getattr(self, "_force", set()):
                continue
            getattr(self, "_force", set()).discard(vid)
            self._fixing = True
            try:
                if not (not video_needs_fix(info) and container_bad(path) and self._remux_fast(ffmpeg, vid, path, self._key(path), info, fix=True)):
                    self._make(ffmpeg, vid, path, self._key(path), info, fix=True)
            finally:
                self._fixing = False

    def _todo(self):
        lib = self.server.library
        up = self.server.upscaler
        recent = getattr(up, "prio", set()) if up else set()
        out = []
        for vid, path in list(lib.media.items()):
            if not path or path.startswith(("http://", "https://")) or not os.path.isfile(path):
                continue
            if os.path.splitext(path)[1].lower() in AUDIO_EXT:
                continue
            try:
                key = self._key(path)
            except OSError:
                continue
            d = self.data.get(vid)
            if d and d.get("src") == key and ((d.get("skip") and d.get("sv") == 2) or os.path.isfile(d.get("path", ""))):
                continue
            try:
                mt = os.path.getmtime(path)
            except OSError:
                mt = 0
            recheck = bool(d and d.get("src") == key and d.get("skip"))     # déjà vu avant : seulement le rangement rapide
            out.append((0 if vid in recent else 1, -mt, vid, path, key, recheck))
        out.sort()
        return out

    def _pass(self):
        ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        up = self.server.upscaler
        if not ffmpeg or not ffprobe or not up:
            return
        for _, _, vid, path, key, recheck in self._todo():
            if not self.on or self._busy():
                return
            try:
                if shutil.disk_usage(self.dir()).free < self.MIN_FREE:
                    self.status = "Disque presque plein : versions 4G en pause"
                    return
            except OSError:
                return
            try:
                info = up.probe(ffprobe, path)
            except Exception:
                self.data[vid] = {"src": key, "skip": 1}
                self._save()
                continue
            br, h = info.get("br") or 0, info.get("h") or 0
            if recheck:
                if container_bad(path) and h and not video_needs_fix(info):
                    if self._remux_fast(ffmpeg, vid, path, key, info, fix=True):
                        continue
                if not (h and not video_needs_fix(info, path) and self._remux_fast(ffmpeg, vid, path, key, info)):
                    self.data[vid] = {"src": key, "skip": 1, "sv": 2}
                    self._save()
                continue
            if container_bad(path) and h and not video_needs_fix(info) and self._remux_fast(ffmpeg, vid, path, key, info, fix=True):
                continue                                               # AVI/WMV… avec une bonne image : juste rangée en MP4
            if video_needs_fix(info, path):
                self._make(ffmpeg, vid, path, key, info, fix=True)     # illisible sur beaucoup de téléphones : copie réparée
                continue
            light_enough = info.get("codec") == "h264" and h <= 1100 and 0 < br <= 3500000 and info.get("ac") in ("aac", "mp3")
            if 0 < br <= 3200000 and h <= 1100:
                light_enough = True
            if h == 0 or light_enough:
                if h and self._remux_fast(ffmpeg, vid, path, key, info):
                    continue                                       # déjà léger, mais rangé pour démarrer vite de loin
                self.data[vid] = {"src": key, "skip": 1, "sv": 2}  # déjà léger et bien rangé : l'original suffit
                self._save()
                continue
            self._make(ffmpeg, vid, path, key, info)

    def _remux_fast(self, ffmpeg, vid, path, key, info, fix=False):
        """MP4 avec son sommaire à la fin (ou MKV) : le téléphone fait plusieurs allers-retours avant de démarrer.
        Copie rangée « démarrage rapide », sans réencoder (quelques secondes, même qualité)."""
        ext = os.path.splitext(path)[1].lower()
        need = False
        if fix:
            need = info.get("codec") in ("h264", "hevc") and info.get("ac") in ("aac", "mp3", "ac3", "eac3", "")
        elif ext in (".mp4", ".m4v", ".mov"):
            try:
                with open(path, "rb") as f:
                    need = DavSites.mp4_layout(f.read(1024 * 1024)) == "index_fin"
            except Exception:
                need = False
        elif ext == ".mkv" and info.get("codec") in ("h264", "hevc") and info.get("ac") in ("aac", "mp3", "ac3", "eac3"):
            need = True
        if not need:
            return False
        out = os.path.join(self.dir(), vid + ".mp4")
        tmp = out + ".tmp"
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", path, "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(path),
               "-c", "copy"] + (["-tag:v", "hvc1"] if info.get("codec") == "hevc" else []) + ["-movflags", "+faststart", "-f", "mp4", tmp]
        self.status = "Démarrage rapide : " + os.path.basename(path)
        if not self._run(cmd):
            try:
                os.remove(tmp)
            except OSError:
                pass
            return False
        os.replace(tmp, out)
        self.data[vid] = {"src": key, "path": out, "size": os.path.getsize(out), "t": int(time.time()), "fix": 1 if fix else 0, "remux": 1}
        self._save()
        self.server.event("✓ Démarrage rapide préparé : " + os.path.basename(path))
        return True

    def _make(self, ffmpeg, vid, path, key, info, fix=False):
        out = os.path.join(self.dir(), vid + ".mp4")
        tmp = out + ".tmp"
        name = os.path.basename(path)
        self.status = ("Réparation de l'image : " if fix else "Version 4G : ") + name
        up = self.server.upscaler
        try:
            up._detect(ffmpeg)
        except Exception:
            pass
        rate = ["-maxrate", self.RATE, "-bufsize", "5M"]
        head = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", path, "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(path),
                "-vf", ("yadif=0:-1:1," if info.get("fo") in ("tt", "bb", "tb", "bt") else "") + "scale=-2:'min(1080,ih)':flags=bicubic,format=yuv420p",
                "-g", "48", "-keyint_min", "24"]
        tail = ["-c:a", "aac", "-b:a", "128k", "-ac", "2", "-movflags", "+faststart", "-f", "mp4", tmp]
        hw = getattr(up, "hw", "") or ""
        tries = []
        if hw == "h264_nvenc":
            tries.append(["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "26", "-b:v", "2000k"] + rate)
        elif hw == "h264_qsv":
            tries.append(["-c:v", "h264_qsv", "-preset", "medium", "-global_quality", "25", "-look_ahead", "0"] + rate)
        elif hw == "h264_amf":
            tries.append(["-c:v", "h264_amf", "-quality", "balanced", "-rc", "vbr_peak", "-b:v", "2000k"] + rate)
        tries.append(["-c:v", "libx264", "-threads", str(max(2, (os.cpu_count() or 4) // 2)), "-preset", "veryfast", "-crf", "24", "-tune", "film", "-profile:v", "high", "-level", "4.1"] + rate)
        ok = False
        for enc in tries:
            if self._run(head + enc + tail):
                ok = True
                break
            if self._busy():
                break
        if ok and not fix and os.path.getsize(tmp) > os.path.getsize(path) * 0.8:
            # l'original est déjà léger (souvent du HEVC bien compressé) : la copie ne servirait à rien
            try:
                os.remove(tmp)
            except OSError:
                pass
            self.data[vid] = {"src": key, "skip": 1}
            self._save()
            self.server.event("Version 4G inutile pour %s : l'original est déjà léger, il est gardé." % name)
            return
        if ok:
            os.replace(tmp, out)
            self.data[vid] = {"src": key, "path": out, "size": os.path.getsize(out), "t": int(time.time()), "fix": 1 if fix else 0}
            self._save()
            if fix:
                self.server.event("✓ Image réparée pour les téléphones : " + name)
            else:
                self.server.event("✓ Version 4G/5G prête : %s (%s au lieu de %s)" % (name, human_size(os.path.getsize(out)), human_size(os.path.getsize(path))))
        else:
            try:
                os.remove(tmp)
            except OSError:
                pass
            if not self._busy():
                self.data[vid] = {"src": key, "skip": 1}
                self._save()

    def _run(self, cmd):
        idle = 0x00000040 if IS_WIN else 0          # priorité « basse » : ton PC reste fluide
        try:
            self.proc = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW | idle)
        except Exception:
            return False
        while self.proc.poll() is None:
            if self._busy() or not self.on:
                self.proc.kill()         # quelqu'un regarde ou un jeu démarre : on arrête, on reprendra plus tard
                self.proc.wait()
                return False
            time.sleep(2)
        rc = self.proc.returncode
        return rc == 0 and os.path.isfile(cmd[-1]) and os.path.getsize(cmd[-1]) > 1024


class FastServer(ThreadingHTTPServer):
    """serveur HTTP réglé pour la vidéo : plus de demandes en attente, grosses réserves d'envoi"""
    request_queue_size = 128
    daemon_threads = True


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        BaseHTTPRequestHandler.setup(self)
        try:
            self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.connection.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 1024 * 1024)
        except Exception:
            pass

    protocol_version = "HTTP/1.1"
    server_version = "FLIXORA"
    app = None  # FlixoraServer
    timeout = 300        # connexion muette (téléphone qui perd le réseau) : libérée au bout de 5 min
    public = False       # vrai pour la porte Internet (Funnel)

    def _ip(self):
        """vraie adresse de la personne (derrière Funnel, Tailscale la transmet dans X-Forwarded-For)"""
        if self.public:
            fwd = (self.headers.get("X-Forwarded-For") or "").split(",")[0].strip()
            return fwd or "internet"
        return self.client_address[0]

    def log_message(self, *args):
        pass

    def _send_json(self, obj, status=200):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def _proxy(self, peer, rpath, qs, stat_vid=None, client=""):
        """relaie une image ou une vidéo d'un autre FLIXORA Server (avance/retour rapide compris)"""
        qs = list(qs) + [("c", peer["key"])]
        url = peer["url"].rstrip("/") + rpath + "?" + urllib.parse.urlencode(qs)
        return self._proxy_url(url, stat_vid, client, {"X-Code": peer["key"]})

    def _serve_dav_fast(self, url, vid, client, total, mt=0):
        """film d'un site dont le début est gardé sur le PC : on envoie ce début tout de suite,
        puis la suite arrive du site (le relais habituel) dans la même réponse"""
        dav = self.app.dav
        hp, tp = dav.head_paths(url, total, mt)
        H = min(dav.HEAD, total)
        want = self.headers.get("Range") or ""
        m = re.match(r"bytes=(\d*)-(\d*)$", want.strip())
        if m and m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else total - 1
        elif m and m.group(2):                      # « les N derniers octets »
            start, end = max(0, total - int(m.group(2))), total - 1
        else:
            start, end = 0, total - 1
        end = min(end, total - 1)
        if start >= total:
            self.send_response(416)
            self.send_header("Content-Range", "bytes */%d" % total)
            self.end_headers()
            return
        tail_ok = os.path.isfile(tp) and total > H
        from_tail = tail_ok and start >= total - dav.TAIL
        if start >= H and not from_tail:
            return self._proxy_url(url, vid, client)      # au milieu du film : directement depuis le site
        key = (client, vid)
        st = self.app.streams.get(key) or {"vid": vid, "ip": client, "who": self.app.who_is(client),
                                            "since": time.time(), "last": time.time(), "bytes": 0}
        self.app.streams[key] = st
        ext = os.path.splitext(urllib.parse.urlsplit(url).path)[1].lower()
        self.send_response(206 if m else 200)
        self.send_header("Content-Type", {".mkv": "video/x-matroska", ".webm": "video/webm", ".avi": "video/x-msvideo",
                                          ".mov": "video/quicktime"}.get(ext, "video/mp4"))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        if m:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, total))
        self.end_headers()

        def out(b):
            self.wfile.write(b)
            self.app.tx_bytes += len(b)
            st["bytes"] += len(b)
            st["last"] = time.time()
        try:
            pos = start
            src, base = (tp, total - dav.TAIL) if from_tail else (hp, 0)
            local_end = min(end, base + os.path.getsize(src) - 1)
            with open(src, "rb") as f:
                f.seek(pos - base)
                while pos <= local_end:
                    b = f.read(min(256 * 1024, local_end - pos + 1))
                    if not b:
                        break
                    out(b)
                    pos += len(b)
            if pos > end:
                return
            # la suite : demandée au site (la connexion s'ouvre pendant que le téléphone lit le début)
            sp = urllib.parse.urlsplit(url)
            h = {"User-Agent": "FLIXORA", "Range": "bytes=%d-%d" % (pos, end)}
            if sp.username is not None:
                h["Authorization"] = DavSites._auth(urllib.parse.unquote(sp.username), urllib.parse.unquote(sp.password or ""))
            clean = urllib.parse.urlunsplit((sp.scheme, sp.hostname + (":%d" % sp.port if sp.port else ""), sp.path, sp.query, ""))
            host = sp.hostname

            class KeepRange(urllib.request.HTTPRedirectHandler):
                def redirect_request(self, req, fp, code, msg, headers, newurl):
                    new = super().redirect_request(req, fp, code, msg, headers, newurl)
                    if new is not None:
                        if urllib.parse.urlsplit(newurl).hostname != host:
                            new.headers.pop("Authorization", None)
                            new.unredirected_hdrs.pop("Authorization", None)
                        new.headers["Range"] = h["Range"]
                    return new
            resp = urllib.request.build_opener(KeepRange).open(urllib.request.Request(clean, headers=h), timeout=30)
            try:
                skip = pos if resp.status == 200 else 0
                while skip > 0:
                    b = resp.read(min(1024 * 1024, skip))
                    if not b:
                        break
                    skip -= len(b)
                left = end - pos + 1
                while left > 0:
                    b = resp.read(min(256 * 1024, left))
                    if not b:
                        break
                    out(b)
                    left -= len(b)
            finally:
                resp.close()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        except Exception:
            self.close_connection = True

    _RANGE_NOTE = {}

    def _proxy_url(self, url, stat_vid=None, client="", extra=None):
        """relaie une vidéo ou une image d'un site de stockage ou d'un autre FLIXORA Server.
        Avance/retour rapide : on demande au site la partie voulue (Range). S'il renvoie le film depuis
        le début, FLIXORA saute lui-même jusqu'au bon endroit au lieu de renvoyer le début."""
        h = {"User-Agent": "FLIXORA"}
        h.update(extra or {})
        sp = urllib.parse.urlsplit(url)
        if sp.username is not None:          # identifiant du site de stockage : envoyé en en-tête, pas dans l'adresse
            h["Authorization"] = DavSites._auth(urllib.parse.unquote(sp.username), urllib.parse.unquote(sp.password or ""))
            url = urllib.parse.urlunsplit((sp.scheme, sp.hostname + (":%d" % sp.port if sp.port else ""), sp.path, sp.query, ""))
        host = urllib.parse.urlsplit(url).hostname or ""
        want = self.headers.get("Range") or ""
        m = re.match(r"bytes=(\d*)-(\d*)$", want.strip())
        r_start = int(m.group(1)) if m and m.group(1) else 0
        r_end = int(m.group(2)) if m and m.group(2) else None
        if want:
            h["Range"] = want

        class KeepRange(urllib.request.HTTPRedirectHandler):
            # le site peut rediriger vers son serveur de fichiers : on garde la partie demandée,
            # et on n'envoie le mot de passe qu'au site lui-même
            def redirect_request(self, req, fp, code, msg, headers, newurl):
                new = super().redirect_request(req, fp, code, msg, headers, newurl)
                if new is not None:
                    if urllib.parse.urlsplit(newurl).hostname != host:
                        new.headers.pop("Authorization", None)
                        new.unredirected_hdrs.pop("Authorization", None)
                    if want:
                        new.headers["Range"] = want
                return new
        opener = urllib.request.build_opener(KeepRange)
        try:
            resp = opener.open(urllib.request.Request(url, headers=h), timeout=30)
            status = resp.status
        except urllib.error.HTTPError as e:
            resp, status = e, e.code
        except Exception:
            return self._send_json({"error": "Le serveur ou le site de stockage ne répond pas"}, 502)
        st = None
        if stat_vid:
            key = (client, stat_vid)
            st = self.app.streams.get(key) or {"vid": stat_vid, "ip": client, "who": self.app.who_is(client),
                                                "since": time.time(), "last": time.time(), "bytes": 0}
            self.app.streams[key] = st
        try:
            try:
                total = int(resp.headers.get("Content-Length") or 0)
            except ValueError:
                total = 0
            skip, limit = 0, None
            out_status, out_len, out_range = status, resp.headers.get("Content-Length"), resp.headers.get("Content-Range")
            if want and status == 200 and m:
                # le site a ignoré la demande de partie : on fabrique nous-mêmes la bonne réponse
                if total and r_start < total:
                    end = min(r_end if r_end is not None else total - 1, total - 1)
                    skip, limit = r_start, end - r_start + 1
                    out_status, out_len = 206, str(limit)
                    out_range = "bytes %d-%d/%d" % (r_start, end, total)
                if stat_vid and r_start > 0 and not Handler._RANGE_NOTE.get(host):
                    Handler._RANGE_NOTE[host] = "slow"
                    self.app.event("⚠ %s ne permet pas d'avancer directement dans les vidéos : FLIXORA saute "
                                   "lui-même jusqu'au bon moment (plus lent sur un gros film)." % host)
            elif want and status == 206 and stat_vid and r_start > 0 and not Handler._RANGE_NOTE.get(host):
                Handler._RANGE_NOTE[host] = "ok"
                self.app.event("✓ %s : avance rapide dans les vidéos OK" % host)
            elif stat_vid and status >= 400:
                self.app.event("⚠ %s a répondu « erreur %d » pour une vidéo" % (host, status))
            while skip > 0:                     # on lit et on jette le début (seulement si le site l'impose)
                b = resp.read(min(1024 * 1024, skip))
                if not b:
                    break
                skip -= len(b)
            self.send_response(out_status)
            ctype = resp.headers.get("Content-Type") or ""
            if stat_vid and (not ctype or "octet-stream" in ctype or "binary" in ctype or ctype.startswith("text/")):
                ext = os.path.splitext(urllib.parse.urlsplit(url).path)[1].lower()
                ctype = {".mkv": "video/x-matroska", ".webm": "video/webm", ".avi": "video/x-msvideo",
                         ".mov": "video/quicktime", ".mp3": "audio/mpeg"}.get(ext, "video/mp4")
            if ctype:
                self.send_header("Content-Type", ctype)
            if out_len:
                self.send_header("Content-Length", out_len)
            if out_range:
                self.send_header("Content-Range", out_range)
            if resp.headers.get("Cache-Control"):
                self.send_header("Cache-Control", resp.headers["Cache-Control"])
            self.send_header("Accept-Ranges", "bytes")
            if not out_len:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            left = limit
            while left is None or left > 0:
                chunk = resp.read(256 * 1024 if left is None else min(256 * 1024, left))
                if not chunk:
                    break
                if left is not None:
                    left -= len(chunk)
                self.wfile.write(chunk)
                self.app.tx_bytes += len(chunk)
                if st is not None:
                    st["bytes"] += len(chunk)
                    st["last"] = time.time()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass                                # le lecteur a avancé ailleurs : il a fermé cette demande
        finally:
            try:
                resp.close()
            except Exception:
                pass

    def _authorized(self, query):
        code = self.headers.get("X-Code") or (query.get("c") or [""])[0]
        if not code:
            return False
        ip = self._ip()
        now = time.time()
        # une vraie connexion Discord passe toujours, même si ce téléphone a été bloqué avant (ancienne clé)
        real = self._real_key(code)
        with _FAILS_LOCK:
            f = _FAILS.get(ip)
            if f and now - f[1] > 600:
                _FAILS.pop(ip, None)
                f = None
            if f and f[0] >= 10 and not real:
                return False             # trop d'essais ratés : cette adresse attend 10 minutes
        ok = self._check_code(code)
        if ok and real:
            with _FAILS_LOCK:
                _FAILS.pop(ip, None)
        if not ok and not real and code not in (self.app.cfg.get("keys") or {}):   # une ancienne clé connue n'est pas une attaque
            with _FAILS_LOCK:
                f = _FAILS.setdefault(ip, [0, now])
                f[0] += 1
                if f[0] == 10:
                    self.app.event("Trop de codes faux depuis %s : bloqué 10 minutes" % ip)
        return ok

    def _real_key(self, code):
        """clé Discord bien signée par FLIXORA (même si l'accès a été retiré) : jamais comptée comme une attaque"""
        try:
            if not code.startswith("dc:"):
                return False
            _, uid, sig = code.split(":", 2)
            sec = (self.app.cfg.get("discord_bot") or {}).get("secret") or ""
            good = hmac.new(sec.encode(), uid.encode(), hashlib.sha256).hexdigest()[:len(sig)]
            return bool(sec) and len(sig) >= 16 and hmac.compare_digest(good, sig)
        except Exception:
            return False

    def _check_code(self, code):
        if self.public and code == self.app.cfg["code"]:
            return False          # par Internet : jamais le code à 4 chiffres, seulement les clés longues
        return self._check_code2(code)

    def _check_code2(self, code):
        if code == self.app.cfg["code"]:
            # le code à 4 chiffres ne sert plus qu'au PC lui-même (tout le monde se connecte avec Discord)
            return self.client_address[0] in ("127.0.0.1", "::1") and not self.public
        if code.startswith("ml:"):
            # compte e-mail accepté par le propriétaire
            if not self.app.mail_ok(code):
                return False
            keys = self.app.cfg.setdefault("keys", {})
            if code not in keys:
                em_, a_ = self.app.mail_by_id(code.split(":")[1])
                keys[code] = {"who": (a_ or {}).get("name") or "E-mail", "t": time.time(), "kind": "invite",
                              "acc_id": code.split(":")[1], "mail": em_ or ""}
                save_config(self.app.cfg)
        elif not code.startswith("dc:") and self.app.cfg.get("discord_only", True):
            return False                  # anciennes clés désactivées : connexion Discord obligatoire
        if code.startswith("dc:"):
            # compte Discord accepté par le bot (rôle FLIXORA) : pas de code à coller
            if not self.app.bot.discord_ok(code):
                return False
            keys = self.app.cfg.setdefault("keys", {})
            if code not in keys:
                keys[code] = {"who": "Discord " + code.split(":")[1][-4:], "t": time.time(), "kind": "invite",
                              "acc_id": code.split(":")[1], "discord": code.split(":")[1]}
                save_config(self.app.cfg)
            k0 = keys.get(code) or {}
            if str(k0.get("who", "")).startswith("Discord ") and not k0.get("named"):
                k0["named"] = True                  # le vrai pseudo Discord, une fois (en arrière-plan)
                def _name(k0=k0, uid=code.split(":")[1]):
                    try:
                        u = self.app.bot.rest("GET", "/users/%s" % uid) or {}
                        n = u.get("global_name") or u.get("username")
                        if n:
                            k0["who"] = n
                            save_config(self.app.cfg)
                    except Exception:
                        k0["named"] = False
                threading.Thread(target=_name, daemon=True).start()
        k = (self.app.cfg.get("keys") or {}).get(code)
        if k is None:
            return False
        # on retient qui utilise cette clé (pour la page « Téléphones invités »)
        now = time.time()
        k["ip"] = self.client_address[0]
        ph = (self.headers.get("X-Phone") or "").strip()[:60]
        if ph:
            k["phone"] = ph
        if (self.headers.get("X-Device") or "").upper() == "PC" or ph.upper().startswith("PC"):
            k["pc"] = 1
        name = urllib.parse.unquote(self.headers.get("X-Account-Name") or "").strip()[:40]
        if name:
            k["acc"] = name
        acc_id = self._account()
        if acc_id and not k.get("acc_id"):
            k["acc_id"] = acc_id          # la clé est liée au premier compte qui l'utilise
        if now - k.get("last", 0) > 60:
            k["last"] = now
            save_config(self.app.cfg)
        else:
            k["last"] = max(k.get("last", 0), now - 59)
        return True

    def _is_owner(self):
        """seul le propriétaire (son compte sur son téléphone) peut inviter ou retirer des gens"""
        acc = self._account()
        if not acc or acc != self.app.cfg.get("owner_acc") or self.app.account_blocked(acc):
            return False
        if not self.app.account_key_ok(acc, self.headers.get("X-Account-Key") or ""):
            return False
        # une clé d'invité ne donne jamais les droits du propriétaire, sauf si c'est son compte qui l'utilise depuis le début
        code = self.headers.get("X-Code") or ""
        k = (self.app.cfg.get("keys") or {}).get(code)
        if isinstance(k, dict) and k.get("kind") == "invite" and k.get("acc_id") != acc:
            return False
        return True

    def _device(self):
        """« PC de Christ » ou « Téléphone de Matheo » : quel appareil et à qui il est"""
        ph = (self.headers.get("X-Phone") or "").strip()[:60]
        pc = (self.headers.get("X-Device") or "").upper() == "PC" or ph.upper().startswith("PC")
        name = urllib.parse.unquote(self.headers.get("X-Account-Name") or "").strip()[:40]
        if not name or name in ("PC", "PC Windows"):
            k = (self.app.cfg.get("keys") or {}).get(self.headers.get("X-Code") or "")
            if isinstance(k, dict):
                name = k.get("acc") or k.get("who") or ""
            elif (self.headers.get("X-Code") or "") == self.app.cfg.get("code"):
                name = "toi"
        name = re.sub(r"^(PC|Téléphone|Telephone)\s+(de\s+)?", "", name or "", flags=re.I).strip()
        label = ("PC" if pc else "Téléphone") + (" de " + name if name else "")
        if not pc and ph and ph.upper() not in ("PC", "PC WINDOWS"):
            label += " (%s)" % ph
        return pc, label

    def _reviewer(self, query):
        """qui donne son avis : son compte, sinon sa clé (jamais affichée)"""
        acc = self._account()
        if acc:
            return "a" + acc
        code = self.headers.get("X-Code") or (query.get("c") or [""])[0]
        return "k" + hashlib.sha1(code.encode("utf-8")).hexdigest()[:16] if code else ""

    def _reviewer_name(self):
        name = urllib.parse.unquote(self.headers.get("X-Account-Name") or "").strip()[:40]
        if name and name != "PC":
            return name
        k = (self.app.cfg.get("keys") or {}).get(self.headers.get("X-Code") or "")
        return (k.get("acc") if isinstance(k, dict) else "") or "Invité"

    def _account(self):
        """compte Discord du téléphone (chaque personne de la famille a le sien)"""
        acc = re.sub(r"[^0-9]", "", self.headers.get("X-Account") or "")[:24]
        return acc

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(url.path)
        query = urllib.parse.parse_qs(url.query)
        client = self._ip()
        self._stream = None
        try:
            if path in ("/api/pair", "/api/pair/status") and self.public:
                return self._send_json({"error": "Relier marche seulement sur le Wi-Fi de la maison"}, 403)
            if path == "/api/pair":
                # un téléphone demande à se relier : le PC doit accepter
                name = (query.get("name") or ["Téléphone"])[0][:60]
                req = self.app.new_pair_request(name, client)
                return self._send_json({"req": req, "name": socket.gethostname()})
            if path == "/api/pair/status":
                req = (query.get("req") or [""])[0]
                state = self.app.pairs.get(req, {}).get("state", "no")
                out = {"state": state, "name": socket.gethostname()}
                if state == "ok":
                    # clé permanente rien que pour ce téléphone (donnée une seule fois)
                    p = self.app.pairs.get(req, {})
                    if not p.get("key"):
                        p["key"] = self.app.new_key(p.get("name") or "Téléphone")
                    out["code"] = p["key"]
                    out["hosts"] = all_hosts()
                return self._send_json(out)
            if path == "/api/pairs":
                if not self._authorized(query) or not self._is_owner():
                    return self._send_json({"error": "owner"}, 403)
                return self._send_json({"pairs": self.app.pending_pairs()})
            if path.startswith("/api/manage/"):
                return self._manage(path[len("/api/manage/"):], query, "GET")
            if path == "/api/invites":
                if not self._authorized(query) or not self._is_owner():
                    return self._send_json({"error": "owner"}, 403)
                return self._send_json({"invites": self.app.invites()})
            if path in ("/app", "/app/") and (query.get("k") or [""])[0]:
                # FLIXORA Web (navigateur) : l'interface Netflix, avec la connexion Discord de la personne
                k = (query.get("k") or [""])[0]
                keys = self.app.cfg.get("keys") or {}
                if k.startswith(("dc:", "ml:")) and not self._check_code2(k):     # lien « Regarder » de Discord : clé créée à la 1re visite
                    return self._send_json({"error": "code"}, 403)
                keys = self.app.cfg.get("keys") or {}
                if k != self.app.cfg["code"] and k not in keys:
                    return self._send_json({"error": "code"}, 403)
                nm = re.sub(r"[\x00-\x1f<>]", "", (query.get("n") or [""])[0]).strip()[:40]
                if k.startswith("dc:") and nm:
                    keys[k]["acc"] = keys[k]["who"] = nm
                who = (keys.get(k) or {}).get("who") or "Moi"
                if who == "Téléphones déjà reliés":
                    who = "Moi"
                if k in keys:
                    keys[k]["phone"] = "PC Windows"
                    keys[k]["last"] = time.time()
                    keys[k]["ip"] = client
                html, _ = web_files()
                if (query.get("tv") or [""])[0] == "1" and web_tv():
                    html = web_tv()              # télé : la version légère, rapide même sur une vieille télé
                acc = "9" + str(int(hashlib.sha256(k.encode()).hexdigest()[:14], 16))[:17]
                dc = k.startswith("dc:")
                if dc or k.startswith("ml:"):
                    acc = k.split(":")[1]          # connecté par Discord ou e-mail : même compte que sur son téléphone
                prof = None
                if k.startswith("ml:"):
                    em_, a_ = self.app.mail_by_id(acc)
                    prof = {"id": acc, "name": (a_ or {}).get("name") or "Moi", "user": (em_ or "").split("@")[0], "email": em_ or "",
                            "kind": "web", "mail": 1, "color": "#ffffff"}
                if dc:
                    try:
                        prof = dprof_get(acc, self.app.bot.token())
                    except Exception:
                        prof = None
                inject = ('<script>window.DESKTOP={code:%s,name:%s,who:%s,acc:%s,dc:%s,prof:%s};</script>' % (
                    json.dumps(k), json.dumps(socket.gethostname()), json.dumps(who), json.dumps(acc),
                    "true" if dc else "false", json.dumps(prof).replace("</", "<\\/"))).encode("utf-8")
                if (query.get("tv") or [""])[0] != "1":
                    inject += cursor_style(self.app.cfg).encode("utf-8")
                html = html.replace(b"<head>", b"<head>" + inject, 1)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(html)
                return
            if path in ("/cursor.png", "/app/cursor.png"):
                if not os.path.isfile(CURSOR_FILE):
                    return self._send_json({"error": "aucun"}, 404)
                with open(CURSOR_FILE, "rb") as f_:
                    data = f_.read()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=31536000")
                self.end_headers()
                self.wfile.write(data)
                return
            if path in ("/", "/app", "/app/"):
                # l'appli pour regarder sur le PC a été retirée : on regarde sur le téléphone
                page = ("<html><body style='background:#000;color:#fff;font-family:Segoe UI,sans-serif;text-align:center;padding-top:20vh'>"
                        "<h1 style='color:#ffffff'>FLIXORA</h1><p>Regarde tes films et séries sur ton téléphone.</p></body></html>").encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            if False:
                html, _ = web_files()
                inject = ('<script>window.DESKTOP={code:%s,name:%s};</script>' % (
                    json.dumps(self.app.cfg["code"]), json.dumps(socket.gethostname()))).encode("utf-8")
                html = html.replace(b"<head>", b"<head>" + inject, 1)
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(html)
                return
            if path in ("/logo.png", "/app/logo.png"):
                _, logo = web_files()
                self.send_response(200)
                self.send_header("Content-Type", "image/png")
                self.send_header("Content-Length", str(len(logo)))
                self.end_headers()
                self.wfile.write(logo)
                return
            if path == "/api/ping":
                ok = self._authorized(query)
                if ok:
                    pc_, lab_ = self._device()
                    self.app.event(("PC connecté : " if pc_ else "Téléphone connecté : ") + lab_ + "  ·  " + client)
                out = {"app": APP_NAME, "name": socket.gethostname(), "ok": ok}
                if ok:
                    out["hosts"] = all_hosts()
                    code = self.headers.get("X-Code") or ""
                    if not self.public and code == self.app.cfg["code"] and self.headers.get("X-Want-Key") == "1":
                        # appareil relié avec l'ancien code commun : il reçoit sa clé à lui (marche aussi par Internet)
                        who = (self.headers.get("X-Phone") or "Téléphone").strip()[:60]
                        out["key"] = self.app.new_key(who, "pair")
                        self.app.event("✓ Clé personnelle donnée à " + who)
                return self._send_json(out)
            if not self._authorized(query):
                return self._send_json({"error": "code"}, 403)
            acc = self._account()
            if acc and (self.app.account_blocked(acc) or not self.app.account_key_ok(acc, self.headers.get("X-Account-Key") or "")):
                return self._send_json({"error": "blocked"}, 423)
            if path.startswith("/api/store/"):
                return self._send_json(self.app.store_get(path[len("/api/store/"):], acc))
            local = client in ("127.0.0.1", "::1") and not self.public
            up = self.app.upscaler
            if path == "/api/catalog" and query.get("fast"):
                cat = self.app.library.catalog if self.app.library.catalog.get("items") else self.app.library.scan()
                if query.get("nopeers"):
                    # un autre FLIXORA Server demande nos films : seulement les nôtres (pas de boucle entre serveurs)
                    cat = dict(cat, items=getattr(self.app.library, "local_items", cat.get("items", [])))
                out = dict(cat if local or not up else up.phone_catalog(cat))
                acc = self._account()
                out["announces"] = self.app.cfg.get("announces") or []
                if acc and not query.get("nopeers"):
                    out["tickets"] = self.app.tickets_for(acc)
                    out["owner"] = acc == self.app.cfg.get("owner_acc")   # la liste rapide dit aussi qui est le propriétaire
                return self._send_json(out)
            if path.startswith("/api/crop/"):
                # bandes noires incrustées dans le fichier : le téléphone agrandit l'image pour les enlever
                if not self._authorized(query):
                    return self._send_json({"error": "code"}, 403)
                p = self.app.library.media.get(path[len("/api/crop/"):])
                if not p:
                    return self._send_json({"error": "absent"}, 404)
                return self._send_json(detect_bars(p))
            if path.startswith("/api/probe/"):
                p = self.app.library.media.get(path[len("/api/probe/"):])
                fp = find_tool("ffprobe")
                if not p or not fp:
                    return self._send_json({"error": "ffmpeg"}, 404)
                try:
                    info = up.probe(fp, ff_source(p)) if up else {}
                except Exception:
                    info = {}
                if not info.get("dur"):
                    try:   # durée de secours : sans elle, le téléphone ne peut ni avancer ni reculer
                        o_ = subprocess.run([fp, "-v", "error", "-show_entries", "format=duration:stream=duration", "-of", "json",
                                             ff_source(p)], capture_output=True, text=True, timeout=40, creationflags=NO_WINDOW).stdout
                        j_ = json.loads(o_ or "{}")
                        ds = [float(x.get("duration") or 0) for x in (j_.get("streams") or [])] + [float((j_.get("format") or {}).get("duration") or 0)]
                        info["dur"] = max(ds) if ds else 0
                    except Exception:
                        pass
                return self._send_json({"dur": info.get("dur", 0), "h": info.get("h", 0), "ac": info.get("ac", "")})
            if path.startswith("/api/fix/"):
                if not up:
                    return self._send_json({"state": "error"})
                return self._send_json(up.fix_now(path[len("/api/fix/"):]))
            if path.startswith("/live/"):
                return self._send_live(path[len("/live/"):], query)
            if path.startswith("/api/tvsrc/"):
                # télé : plusieurs façons de lire, de la meilleure image à la plus sûre. La télé essaie la suivante
                # toute seule si une ne marche pas (erreur, ou image figée pendant que le son continue).
                #  1. le fichier d'origine tel quel (MP4 H.264 jusqu'en 1080p)  2. l'image d'origine mise en morceaux HLS
                #  3. 1080p réencodé en très bonne qualité
                vid = path[len("/api/tvsrc/"):]
                src = self.app.library.media.get(vid) or ""
                code = (query.get("c") or [""])[0] or self.headers.get("X-Code") or ""
                try:
                    t = max(0.0, float((query.get("t") or ["0"])[0]))
                    n = max(0, int((query.get("try") or ["0"])[0]))
                except ValueError:
                    t, n = 0.0, 0
                cq = urllib.parse.quote(code)
                if src.startswith(("http://", "https://")):
                    return self._send_json({"url": "/media/%s?c=%s" % (vid, cq), "hls": False, "dur": 0, "more": False}) if n == 0 \
                        else self._send_json({"error": "fin"}, 404)
                inf_ = self.app.tvhls.info(src) if src else {}
                dur = float((inf_ or {}).get("dur") or 0)
                ok = TvHls.tv_ok(inf_, src)
                ways = []
                if ok and os.path.splitext(src)[1].lower() in (".mp4", ".m4v", ".mov"):
                    ways.append("direct")
                if ok:
                    ways.append("copy")
                ways.append("enc")
                if n >= len(ways):
                    return self._send_json({"error": "fin"}, 404)
                w = ways[n]
                more = n + 1 < len(ways)
                if w == "direct":
                    return self._send_json({"url": "/media/%s?c=%s" % (vid, cq), "hls": False, "dur": dur, "more": more, "way": w})
                key = self.app.tvhls.start(vid, t, client, w)
                if not key:
                    return self._send_json({"error": "ffmpeg", "more": more}, 500)
                return self._send_json({"url": "/hls/%s/index.m3u8?c=%s" % (key, cq), "hls": True, "t": t, "dur": dur, "more": more, "way": w})
            if path.startswith("/hls/"):
                parts = path[len("/hls/"):].split("/")
                if len(parts) != 2:
                    return self._send_json({"error": "?"}, 404)
                if parts[1] == "index.m3u8":
                    txt = self.app.tvhls.playlist(parts[0], (query.get("c") or [""])[0] or self.headers.get("X-Code") or "")
                    if txt is None:
                        return self._send_json({"error": "hls"}, 404)
                    data = txt.encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/vnd.apple.mpegurl")
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(data)
                    return
                sp = self.app.tvhls.segment(parts[0], parts[1])
                if not sp:
                    return self._send_json({"error": "hls"}, 404)
                return self._send_file(sp, "video/mp2t", None)
            if path == "/api/catalog":
                lib = self.app.library
                # 2 secondes au plus pour les nouvelles affiches : le téléphone ne doit jamais attendre
                # (celles trouvées plus tard arrivent à la demande suivante)
                end = time.time() + 2
                before = lib.online.done
                cat = lib.scan()
                while lib.online.pending and time.time() < end:
                    time.sleep(0.25)
                if lib.online.done != before:
                    cat = lib.scan()             # des affiches sont arrivées entre-temps
                pc_, lab_ = self._device()
                self.app.event("Catalogue envoyé au %s (%s)" % (lab_, client))
                self.app.last_phone = (time.time(), client)
                self.app.see_phone(lab_, client, acc,
                                   urllib.parse.unquote(self.headers.get("X-Account-Name") or "")[:40])
                self.app.refresh_stats()
                out = cat if local or not up else up.phone_catalog(cat)
                out = dict(out)
                out["announces"] = self.app.cfg.get("announces") or []     # « Bientôt sur FLIXORA »
                if acc:
                    out = dict(out)
                    out["tickets"] = self.app.tickets_for(acc)
                    out["owner"] = acc == self.app.cfg.get("owner_acc")   # seul le propriétaire peut inviter
                return self._send_json(out)
            for pre in ("/media/", "/img/", "/api/crop/", "/api/probe/", "/live/"):
                if path.startswith(pre):
                    rest = path[len(pre):]
                    peer, orig = self.app.peers.find(rest.split("/", 1)[0])
                    if peer:
                        tail = rest[len(rest.split("/", 1)[0]):]
                        qs = [(k, v) for k, vs in query.items() for v in vs if k != "c"]
                        return self._proxy(peer, pre + urllib.parse.quote(orig) + tail, qs, rest.split("/", 1)[0] if pre == "/media/" else None, client)
            if path == "/api/bot/mail":
                # bouton « Accepter / Refuser » d'un compte e-mail, cliqué dans tes messages privés Discord (le bot relaie)
                code = self.headers.get("X-Code") or ""
                uid = code.split(":")[1] if code.startswith("dc:") and code.count(":") >= 2 else ""
                if uid != OWNER_DISCORD or not self.app.bot.discord_ok(code):
                    return self._send_json({"error": "owner"}, 403)
                act = (query.get("act") or [""])[0]
                em, a = self.app.mail_by_id((query.get("id") or [""])[0])
                if not a:
                    return self._send_json({"error": "Ce compte n'existe plus."}, 404)
                was = a.get("state")
                if act in ("ok", "no"):
                    self.app.mail_set_state(em, act)
                    self.app.event(("✓ Compte e-mail accepté depuis Discord : %s" if act == "ok" else "Compte e-mail refusé depuis Discord : %s") % em)
                return self._send_json({"ok": True, "name": a.get("name") or em, "email": em, "was": was, "state": a.get("state")})
            if path == "/api/bot/continue":
                # le bot Discord demande ce qu'une personne était en train de regarder (/continuer)
                code = self.headers.get("X-Code") or ""
                uid = code.split(":")[1] if code.startswith("dc:") and code.count(":") >= 2 else ""
                prog = self.app.store_get("progress", uid) if uid else {}
                rows = []
                for vid, v in sorted((prog or {}).items(), key=lambda kv: -(kv[1].get("t") or 0) if isinstance(kv[1], dict) else 0):
                    if not isinstance(v, dict) or v.get("w") or not v.get("p"):
                        continue
                    t = self.app.video_title(vid)
                    if not t or t == vid:
                        continue
                    main, _, sub = t.partition("  ·  ")
                    left = int(max(0, (v.get("d") or 0) - (v.get("p") or 0)) // 60)
                    rows.append({"title": main, "sub": sub, "left": ("%d min" % left) if left else ""})
                    if len(rows) >= 8:
                        break
                return self._send_json({"items": rows})
            if path == "/api/requests":
                return self._send_json({"items": self.app.requests_public(self._reviewer(query))})
            if path == "/api/gifts":                      # cadeaux en attente (ex : merci pour ton boost Discord)
                acc = self._account()
                g = (self.app.cfg.get("boost_gifts") or {}).get(acc) if acc else None
                return self._send_json({"boost": int(g or 0)})
            if path.startswith("/api/credits/") or path.startswith("/api/person/"):
                cr = getattr(self.app, "credits_", None)
                if cr is None:
                    cr = self.app.credits_ = Credits(self.app)
                if path.startswith("/api/person/"):
                    v = cr.person(path.rsplit("/", 1)[-1])
                    return self._send_json({"wait": 1} if v is None else {"p": v})
                iid = urllib.parse.unquote(path.rsplit("/", 1)[-1])
                it = next((x for x in (self.app.library.catalog.get("items") or []) if x.get("id") == iid), None)
                if not it:
                    return self._send_json({"error": "titre"}, 404)
                v = cr.get(it.get("type"), it.get("title"), it.get("year"), bool(it.get("anime")))
                return self._send_json({"wait": 1} if v is None else {"c": v})
            if path == "/api/request/search":
                return self._send_json({"items": self.app.request_search((query.get("q") or [""])[0], (query.get("k") or [""])[0])})
            if path == "/api/shop":
                return self._send_json(shop_public((query.get("v") or [""])[0] if isinstance(query.get("v"), list) else query.get("v", ""),
                                                   urls=(query.get("u") or [""])[0] == "1"))
            if path.startswith("/api/shopimg/"):
                sid = re.sub(r"[^0-9A-Za-z_-]", "", path[len("/api/shopimg/"):])
                it_ = next((x for x in shop_load()["items"] if x["id"] == sid), None)
                fp_ = os.path.join(SHOP_DIR, sid + ".img")
                if not it_ or not os.path.isfile(fp_):
                    return self._send_json({"error": "introuvable"}, 404)
                with open(fp_, "rb") as f_:
                    data = f_.read()
                self.send_response(200)
                self.send_header("Content-Type", it_.get("m", "image/webp"))
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Cache-Control", "public, max-age=31536000")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(data)
                return
            if path == "/api/reviews":
                return self._send_json(reviews_summary(self._reviewer(query)))
            if path.startswith(("/media/", "/live/")):
                self.app.last_stream = time.time()      # la mise à jour attend la fin du film
            if path.startswith("/media/"):
                vid = path[len("/media/"):]
                if up:
                    up.prio.add(vid)
                p = self.app.library.media.get(vid)
                if not p:
                    # film pas encore connu (le serveur vient de démarrer) : une analyse, au plus une à la fois
                    if self.app.library.lock.acquire(timeout=15):
                        self.app.library.lock.release()
                    p = self.app.library.media.get(vid)
                    if not p:
                        self.app.library.scan()
                        p = self.app.library.media.get(vid)
                if p and p.startswith(("http://", "https://")):
                    total = getattr(self.app.library, "url_size", {}).get(p, 0)
                    mt = getattr(self.app.library, "url_mtime", {}).get(p, 0)
                    if total and self.app.dav.head_ready(p, total, mt):
                        return self._serve_dav_fast(p, vid, client, total, mt)   # début gardé sur le PC : démarrage immédiat
                    return self._proxy_url(p, vid, client)          # film rangé sur un site de stockage
                if not p or not os.path.isfile(p):
                    return self._send_json({"error": "introuvable"}, 404)
                lm_ = getattr(self.app, "light", None)
                fxp = lm_.file(vid, p) if lm_ and lm_.is_fix(vid) else None
                if not local and fxp:
                    p = fxp                     # copie réparée (image qui ne se fige plus), aussi pour les téléchargements
                elif not local and up and up.phone_file(vid) and not audio_pick(p):
                    p = up.phone_file(vid)      # version 1080p plus légère pour le téléphone
                else:
                    try:
                        fx = audio_fixed(p, self.app.library.cache_dir(), self.app.event)
                        if fx:
                            p = fx              # même film, avec la bonne piste audio en premier
                    except Exception:
                        pass
                key = (client, vid)
                st = self.app.streams.get(key)
                if st and time.time() - st.get("last", 0) > 1800:
                    st = None                    # vieille séance : on rechoisit la version
                if not st:
                    lm = getattr(self.app, "light", None)
                    lf = lm.file(vid, self.app.library.media.get(vid) or "") if lm else None
                    # de loin (4G, 5G, autre Wi-Fi) : la version légère, si l'appli la demande (pas pour les téléchargements)
                    wantl = (query.get("l") or [""])[0] == "1"
                    tvq = (query.get("tv") or [""])[0] == "1"
                    use = bool(lf and wantl and (net_far(self) or lm.is_fix(vid) or tvq))       # copie réparée : aussi sur ton Wi-Fi ; télé : toujours la version légère
                    if tvq and not lf and lm and self.app.upscaler and not str(self.app.library.media.get(vid) or "").startswith(("http://", "https://")):
                        # télé : seulement du MP4 H.264 jusqu'à 1080p ; sinon conversion pendant qu'on regarde (+ copie pour la prochaine fois)
                        src_ = self.app.library.media.get(vid) or ""
                        ffprobe_ = find_tool("ffprobe")
                        inf_ = probe_cached(self.app.upscaler, ffprobe_, src_) if ffprobe_ else {}
                        okv = (os.path.splitext(src_)[1].lower() in (".mp4", ".m4v", ".mov") and (inf_ or {}).get("codec") == "h264"
                               and not video_needs_fix(inf_, src_) and int((inf_ or {}).get("h") or 0) <= 1088)
                        if not okv:
                            lm.want_fix(vid, force=True)
                            self.send_response(302)
                            self.send_header("Location", "/live/%s?c=%s&t=0" % (vid, urllib.parse.quote((query.get("c") or [""])[0])))
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return
                    if wantl and not lf and lm and self.app.upscaler and not str(self.app.library.media.get(vid) or "").startswith(("http://", "https://")):
                        ffprobe_ = find_tool("ffprobe")
                        inf_ = probe_cached(self.app.upscaler, ffprobe_, self.app.library.media.get(vid)) if ffprobe_ else {}
                        if video_needs_fix(inf_, self.app.library.media.get(vid)):
                            # illisible sur beaucoup de téléphones (image figée) : conversion pendant qu'on regarde,
                            # et copie réparée préparée tout de suite pour les prochaines fois
                            lm.want_fix(vid)
                            self.send_response(302)
                            self.send_header("Location", "/live/%s?c=%s&t=0" % (vid, urllib.parse.quote((query.get("c") or [""])[0])))
                            self.send_header("Content-Length", "0")
                            self.end_headers()
                            return
                    st = self.app.streams[key] = {"vid": vid, "ip": client, "who": self.app.who_is(client),
                                                  "since": time.time(), "last": time.time(), "bytes": 0,
                                                  "file": lf if use else None}
                if st.get("file") and os.path.isfile(st["file"]) and (query.get("l") or [""])[0] == "1":
                    p = st["file"]               # même fichier toute la séance (avancer / reculer restent justes)
                st["last"] = time.time()
                self._stream = st
                return self._send_file(p, "video/" + ("x-matroska" if p.lower().endswith(".mkv") else "mp4"),
                                       os.path.basename(p))
            if path.startswith("/trailer/"):
                nm = path[len("/trailer/"):]
                if nm.startswith("x_"):                        # extrait maison (1 minute du film)
                    p = self.app.extraits.path_of(nm[2:].rsplit(".", 1)[0])
                    if not p:
                        return self._send_json({"error": "introuvable"}, 404)
                    return self._send_file(p, "video/mp4", None)
                yt = self.app.library.online.yt
                p = yt.path_of(nm) if yt else None
                if not p:
                    return self._send_json({"error": "introuvable"}, 404)
                return self._send_file(p, "video/mp4", None)
            if path.startswith("/img/"):
                iid = path[len("/img/"):]
                p = self.app.library.images.get(iid)
                if not p or not os.path.isfile(p):
                    return self._send_json({"error": "introuvable"}, 404)
                ext = os.path.splitext(p)[1].lower()
                ctype = {".png": "image/png", ".webp": "image/webp"}.get(ext, "image/jpeg")
                q = query
                try:
                    w = int((q.get("w") or ["0"])[0])
                except Exception:
                    w = 0
                if w:   # vignette allégée (affiches des rangées) : faite une fois, gardée sur le disque
                    th = _thumb(p, max(120, min(800, w)))
                    if th:
                        p, ctype = th, "image/jpeg"
                try:
                    with open(p, "rb") as f:
                        data = f.read()
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(data)))
                    self.send_header("Cache-Control", "public, max-age=31536000, immutable")   # l'adresse change avec l'image (?v=)
                    self.end_headers()
                    self.wfile.write(data)
                    return
                except (ConnectionError, BrokenPipeError, socket.timeout):
                    return
            self._send_json({"error": "?"}, 404)
        except (ConnectionError, BrokenPipeError, socket.timeout):
            pass

    def do_OPTIONS(self):
        """FLIXORA Web (autre site) a le droit d'appeler la connexion par e-mail"""
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")
        self.end_headers()

    def _mail_api(self, path):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(min(n, 4000)).decode("utf-8") or "{}")
        except ValueError:
            body = {}
        ip = self._ip()
        now = time.time()
        with _FAILS_LOCK:
            f = _FAILS.get(ip)
            if f and now - f[1] > 600:
                _FAILS.pop(ip, None)
                f = None
            locked = bool(f and f[0] >= 10)
        if locked:
            out, st = {"error": "Trop d'essais. Attends 10 minutes."}, 429
        elif path == "/api/mail/register":
            out = self.app.mail_register(str(body.get("email") or ""), str(body.get("pass") or ""), str(body.get("name") or ""))
            st = 200 if out.get("ok") else 400
            if out.get("ok"):
                with _FAILS_LOCK:
                    f = _FAILS.setdefault(ip, [0, now])
                    f[0] += 2                     # pas plus de 5 comptes d'un coup depuis la même adresse
        else:
            out = self.app.mail_login(str(body.get("email") or ""), str(body.get("pass") or ""))
            st = 200 if out.get("code") else 403
            if out.pop("bad", False):
                with _FAILS_LOCK:
                    f = _FAILS.setdefault(ip, [0, now])
                    f[0] += 1
        data = json.dumps(out, ensure_ascii=False).encode("utf-8")
        self.send_response(st)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        # une réponse donnée sans lire tout le message laisserait des restes qui abîment la demande suivante :
        # après un envoi, on ferme la connexion (le navigateur en rouvre une autre tout seul)
        self.close_connection = True
        url = urllib.parse.urlparse(self.path)
        path = urllib.parse.unquote(url.path)
        if path in ("/api/mail/register", "/api/mail/login"):
            return self._mail_api(path)
        if path.startswith("/api/manage/"):
            return self._manage(path[len("/api/manage/"):], urllib.parse.parse_qs(url.query), "POST")
        if path.startswith("/api/enhance/"):
            q = urllib.parse.parse_qs(url.query)
            if self.public or self.client_address[0] not in ("127.0.0.1", "::1") or not self._authorized(q):
                return self._send_json({"error": "code"}, 403)
            return self._enhance(path[len("/api/enhance/"):], q)
        if path == "/api/relay":
            if not self._authorized(urllib.parse.parse_qs(url.query)):
                return self._send_json({"error": "code"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                host = json.loads(self.rfile.read(n).decode("utf-8") or "{}").get("host", "")
            except ValueError:
                host = ""
            if re.match(r"^[0-9.]+:\d+$", host) and host != self.app.cfg.get("relay"):
                self.app.cfg["relay"] = host
                save_config(self.app.cfg)
                self.app.event("Téléphone relais enregistré (%s) : ton PC pourra être rallumé à distance" % host)
            return self._send_json({"ok": True})
        if path == "/api/gifts/ack":
            acc = self._account()
            gifts = self.app.cfg.setdefault("boost_gifts", {})
            if acc and gifts.get(acc):
                gifts.pop(acc, None)
                save_config(self.app.cfg)
            return self._send_json({"ok": True})
        if path in ("/api/request", "/api/request/state", "/api/request/vote"):
            q = urllib.parse.parse_qs(url.query)
            if not self._authorized(q):
                return self._send_json({"error": "code"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(min(n, 20000)).decode("utf-8") or "{}")
            except ValueError:
                body = {}
            if path == "/api/request/state":
                if not self._is_owner():
                    return self._send_json({"error": "owner"}, 403)
                ok = self.app.request_state(str(body.get("id") or ""), str(body.get("st") or ""))
                return self._send_json({"ok": ok, "items": self.app.requests_public(self._reviewer(q))})
            if path == "/api/request/vote":
                ok = self.app.request_vote(str(body.get("id") or ""), self._reviewer(q))
                return self._send_json({"ok": ok, "items": self.app.requests_public(self._reviewer(q))})
            err = self.app.request_add(body.get("t"), body.get("n"), self._reviewer(q), self._reviewer_name(),
                                       body.get("y"), body.get("k"), body.get("img"))
            if err:
                return self._send_json({"error": err}, 400)
            return self._send_json({"ok": True, "items": self.app.requests_public(self._reviewer(q))})
        if path == "/api/review":
            q = urllib.parse.parse_qs(url.query)
            if not self._authorized(q):
                return self._send_json({"error": "code"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(min(n, 20000)).decode("utf-8") or "{}")
            except ValueError:
                body = {}
            try:
                r = int(body.get("r") or 0)
            except (TypeError, ValueError):
                r = 0
            t = body.get("t")
            ok = review_put(body.get("id"), self._reviewer(q), self._reviewer_name(), r,
                            None if t is None else re.sub(r"\s+", " ", str(t)).strip())
            return self._send_json({"ok": ok, "all": reviews_summary(self._reviewer(q))})
        if path == "/api/pair/answer":
            if not self._authorized(urllib.parse.parse_qs(url.query)) or not self._is_owner():
                return self._send_json({"error": "owner"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except ValueError:
                body = {}
            req = str(body.get("req") or "")
            if req in self.app.pairs and self.app.pairs[req].get("state") == "wait":
                self.app.answer_pair(req, bool(body.get("ok")))
                return self._send_json({"ok": True})
            return self._send_json({"ok": False})
        if path in ("/api/invite", "/api/invite/revoke"):
            if not self._authorized(urllib.parse.parse_qs(url.query)) or not self._is_owner():
                return self._send_json({"error": "owner"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except ValueError:
                body = {}
            if path == "/api/invite":
                who = re.sub(r"[\x00-\x1f]", "", str(body.get("who") or "")).strip()[:40] or "Invité"
                code = self.app.invite_code(who)
                self.app.event("✓ Invitation créée depuis le téléphone pour %s" % who)
                return self._send_json({"code": code, "who": who, "internet": bool(PUBLIC_URL)})
            who = self.app.revoke_invite(str(body.get("id") or ""))
            if who:
                self.app.event("Accès retiré depuis le téléphone : " + who)
            return self._send_json({"ok": bool(who)})
        if path == "/api/dprof":
            # FLIXORA Web envoie le profil Discord qu'il a reçu : le .exe l'aura aussi
            q_ = urllib.parse.parse_qs(url.query)
            if not self._authorized(q_):
                return self._send_json({"error": "code"}, 403)
            k_ = self.headers.get("X-Code") or (q_.get("c") or [""])[0]
            n = int(self.headers.get("Content-Length") or 0)
            raw_ = self.rfile.read(n) if n else b""          # toujours lire le message, sinon la demande suivante est abîmée
            if not k_.startswith("dc:"):
                return self._send_json({"ok": False})
            try:
                pr = json.loads(raw_[:20000].decode("utf-8") or "{}")
            except ValueError:
                pr = {}
            return self._send_json({"ok": dprof_set(k_.split(":")[1], pr)})
        if path == "/api/discord":
            # FLIXORA pour PC : le profil Discord (pseudo, photo, bannière) à partir du jeton de connexion
            if not self._authorized(urllib.parse.parse_qs(url.query)):
                return self._send_json({"error": "code"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                token = json.loads(self.rfile.read(n).decode("utf-8") or "{}").get("token", "")
            except ValueError:
                token = ""
            if not re.match(r"^[A-Za-z0-9._-]{10,200}$", token or ""):
                return self._send_json({"error": "jeton"}, 400)
            try:
                return self._send_json(discord_profile(token))
            except Exception as e:
                return self._send_json({"error": "Discord a refusé la connexion (%s)" % e}, 502)
        if path.startswith("/api/store/"):
            if not self._authorized(urllib.parse.parse_qs(url.query)):
                return self._send_json({"error": "code"}, 403)
            n = int(self.headers.get("Content-Length") or 0)
            try:
                data = json.loads(self.rfile.read(n).decode("utf-8") or "null")
            except ValueError:
                return self._send_json({"error": "json"}, 400)
            acc = self._account()
            if acc and (self.app.account_blocked(acc) or not self.app.account_key_ok(acc, self.headers.get("X-Account-Key") or "")):
                return self._send_json({"error": "blocked"}, 423)
            self.app.store_set(path[len("/api/store/"):], data, acc)
            return self._send_json({"ok": True})
        return self._upload()

    # ================================================================== gérer la bibliothèque depuis le téléphone
    # (seulement le propriétaire : son Discord) — envoyer, créer un dossier, changer l'image, renommer.
    # Tout reste DANS le dossier des films ou sur une clé USB ajoutée ; aucun film n'est jamais supprimé.

    def _roots(self):
        out = [("main", "Ce PC", self.app.cfg["folder"])]
        meta = self.app.cfg.get("extra_meta") or {}
        for i, f in enumerate(self.app.cfg.get("extra_folders") or []):
            f = os.path.normpath(str(f))
            if os.path.isdir(f):
                lab = (meta.get(f) or {}).get("label") or os.path.basename(f) or f
                out.append(("x%d" % i, "Clé %s (%s)" % (lab, os.path.splitdrive(f)[0] or f) if IS_WIN else lab, f))
        return out

    def _root_for(self, dest):
        for k, name, r in self._roots():
            if k == dest:
                return r
        return None

    @staticmethod
    def _inside(root, rel):
        parts = [safe_name(x) for x in re.split(r"[\\/]+", rel or "")]
        parts = [x for x in parts if x and x not in (".", "..")]
        full = os.path.abspath(os.path.join(root, *parts)) if parts else os.path.abspath(root)
        r = os.path.abspath(root)
        if full != r and not full.startswith(r.rstrip("\\/") + os.sep):
            return None
        return full

    def _owner_root_of(self, p):
        for k, name, r in self._roots():
            ra = os.path.abspath(r)
            if os.path.abspath(p).startswith(ra.rstrip("\\/") + os.sep):
                return ra
        return None

    def _item_place(self, iid):
        """(dossier du titre ou None, fichier vidéo) pour un film / une série du PC ou d'une clé"""
        lib = self.app.library
        it = next((x for x in lib.catalog.get("items") or [] if x.get("id") == iid), None)
        if not it:
            return None, None, None
        if it.get("type") == "serie":
            eps = [e["id"] for se in it.get("seasons") or [] for e in se.get("episodes") or []]
            p = lib.media.get(eps[0]) if eps else None
            if not p or not os.path.isfile(p):
                return it, None, None
            d = os.path.dirname(p)
            if SEASON.search(os.path.basename(d) or ""):
                d = os.path.dirname(d)
            return it, d, p
        p = lib.media.get(iid)
        if not p or not os.path.isfile(p):
            return it, None, None
        d = os.path.dirname(p)
        vids = [n for n in os.listdir(d) if is_video(n)] if os.path.isdir(d) else []
        own = len(vids) <= 3 and os.path.basename(d).lower() not in ("films", "film", "movies", "séries", "series") \
            and os.path.abspath(d) not in [os.path.abspath(r) for _k, _n, r in self._roots()]
        return it, (d if own else None), p

    def _manage(self, what, query, method):
        n = int(self.headers.get("Content-Length") or 0)
        if n:
            self.rfile.read(n)
        # les films et séries s'ajoutent seulement sur le PC (choix de Matheo)
        return self._send_json({"error": "Les films et séries s'ajoutent sur le PC."}, 403)
        if not self._authorized(query) or not self._is_owner():
            if n:
                self.rfile.read(n)
            return self._send_json({"error": "Seul le propriétaire peut faire ça."}, 403)
        lib = self.app.library
        q1 = lambda k, d="": (query.get(k) or [d])[0]

        if what == "dests":
            out = []
            for k, name, r in self._roots():
                try:
                    free = shutil.disk_usage(r).free
                except OSError:
                    free = 0
                out.append({"id": k, "name": name, "free": free})
            return self._send_json({"dests": out})

        if what == "up" and method == "GET":                  # où en est cet envoi ?
            root = self._root_for(q1("dest", "main"))
            full = self._inside(root, q1("path")) if root else None
            if not full:
                return self._send_json({"error": "destination"}, 400)
            part = full + ".flixora-envoi"
            return self._send_json({"have": os.path.getsize(part) if os.path.isfile(part) else 0})

        if what == "up":                                       # un morceau de vidéo
            root = self._root_for(q1("dest", "main"))
            full = self._inside(root, q1("path")) if root else None
            if not full or not is_video(full):
                self.rfile.read(n)
                return self._send_json({"error": "Ce n'est pas une vidéo ou la destination est introuvable."}, 400)
            try:
                off, total = int(q1("off", "0")), int(q1("total", "0"))
            except ValueError:
                off = total = -1
            os.makedirs(os.path.dirname(full), exist_ok=True)
            part = full + ".flixora-envoi"
            have = os.path.getsize(part) if os.path.isfile(part) else 0
            if off != have or total <= 0:
                self.rfile.read(n)
                return self._send_json({"error": "décalage", "have": have}, 409)
            if off == 0:
                try:
                    if shutil.disk_usage(os.path.dirname(full)).free < total + 200 * 1024 * 1024:
                        self.rfile.read(n)
                        return self._send_json({"error": "Pas assez de place sur cette destination."}, 507)
                except OSError:
                    pass
                self.app.event("Réception depuis ton téléphone : %s (%s)" % (os.path.basename(full), human_size(total)))
            got = 0
            with open(part, "ab") as f:
                while got < n:
                    b = self.rfile.read(min(1024 * 1024, n - got))
                    if not b:
                        break
                    f.write(b)
                    got += len(b)
            have += got
            if have < total:
                return self._send_json({"have": have})
            dest = full
            stem, ext = os.path.splitext(full)
            k = 2
            while os.path.exists(dest):                        # jamais écraser un film existant
                dest = "%s (%d)%s" % (stem, k, ext)
                k += 1
            os.replace(part, dest)
            self.app.event("✓ Reçu : %s" % os.path.relpath(dest, root))
            lib.scan()
            self.app.refresh_stats()
            vid = next((k_ for k_, v in lib.media.items() if os.path.abspath(v) == os.path.abspath(dest)), "")
            return self._send_json({"have": have, "done": True, "id": vid})

        body = {}
        if what in ("mkdir", "rename"):
            try:
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
            except ValueError:
                body = {}

        if what == "mkdir":
            root = self._root_for(str(body.get("dest") or "main"))
            full = self._inside(root, str(body.get("path") or "")) if root else None
            if not full or full == os.path.abspath(root):
                return self._send_json({"error": "Nom de dossier invalide."}, 400)
            os.makedirs(full, exist_ok=True)
            self.app.event("Dossier créé depuis le téléphone : %s" % os.path.relpath(full, root))
            return self._send_json({"ok": True})

        if what == "rename":
            it, d, p = self._item_place(str(body.get("id") or ""))
            new = safe_name(str(body.get("title") or ""))
            if not it or not p:
                return self._send_json({"error": "Seuls les titres de ton PC ou de ta clé USB peuvent être renommés."}, 400)
            if not new:
                return self._send_json({"error": "Écris un nom."}, 400)
            if d:
                target = os.path.join(os.path.dirname(d), new)
                if os.path.abspath(target) == os.path.abspath(d):
                    return self._send_json({"ok": True})
                if os.path.exists(target):
                    return self._send_json({"error": "Un dossier porte déjà ce nom."}, 409)
                os.rename(d, target)
            else:
                stem, ext = os.path.splitext(p)
                target = os.path.join(os.path.dirname(p), new + ext)
                if os.path.exists(target):
                    return self._send_json({"error": "Un fichier porte déjà ce nom."}, 409)
                os.rename(p, target)
                for ie in IMG_EXT:                              # son image suit le film
                    if os.path.isfile(stem + ie):
                        os.rename(stem + ie, os.path.join(os.path.dirname(p), new + ie))
            self.app.event("Renommé depuis le téléphone : « %s » → « %s »" % (it.get("title"), new))
            lib.scan()
            self.app.refresh_stats()
            return self._send_json({"ok": True})

        if what == "image":
            it, d, p = self._item_place(q1("id"))
            data = self.rfile.read(n) if n else b""
            if not it or not p:
                return self._send_json({"error": "Seuls les titres de ton PC ou de ta clé USB peuvent avoir une image."}, 400)
            ext = ".png" if data[:8] == b"\x89PNG\r\n\x1a\n" else ".webp" if data[8:12] == b"WEBP" else ".jpg" \
                if data[:3] == b"\xff\xd8\xff" else None
            if not ext or len(data) < 1000:
                return self._send_json({"error": "Ce fichier n'est pas une image (JPG, PNG ou WEBP)."}, 400)
            if d:
                base_ = os.path.join(d, "affiche")
                for ie in IMG_EXT:                              # l'ancienne affiche est gardée à côté, renommée
                    for cand in (base_ + ie, base_ + ie.upper()):
                        if os.path.isfile(cand):
                            old = os.path.join(d, "affiche (ancienne)" + ie)
                            if os.path.exists(old):
                                os.remove(old)
                            os.rename(cand, old)
                target = base_ + ext
            else:
                stem = os.path.splitext(p)[0]
                for ie in IMG_EXT:
                    if os.path.isfile(stem + ie):
                        old = stem + " (ancienne)" + ie
                        if os.path.exists(old):
                            os.remove(old)
                        os.rename(stem + ie, old)
                target = stem + ext
            with open(target, "wb") as f:
                f.write(data)
            self.app.event("Nouvelle image pour « %s » (depuis le téléphone)" % it.get("title"))
            lib.scan()
            self.app.refresh_stats()
            return self._send_json({"ok": True})

        if n:
            self.rfile.read(n)
        return self._send_json({"error": "?"}, 404)

    def _upload(self):
        """envoi depuis le téléphone : désactivé, seul le PC choisit les films et séries"""
        return self._send_json({"error": "désactivé"}, 403)
        url = urllib.parse.urlparse(self.path)
        query = urllib.parse.parse_qs(url.query)
        if urllib.parse.unquote(url.path) != "/api/upload":
            return self._send_json({"error": "?"}, 404)
        if not self._authorized(query):
            return self._send_json({"error": "code"}, 403)
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        name = safe_name((query.get("name") or ["video.mp4"])[0]) or "video.mp4"
        sub = [safe_name(p) for p in re.split(r"[\\/]+", (query.get("folder") or [""])[0])]
        sub = [p for p in sub if p and p not in (".", "..")]
        root = self.app.cfg["folder"]
        dest_dir = os.path.join(root, *sub)
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, name)
        stem, ext = os.path.splitext(dest)
        n = 2
        while os.path.exists(dest):
            dest = "%s (%d)%s" % (stem, n, ext)
            n += 1
        tmp = dest + ".flixora-envoi"
        self.app.event("Réception depuis le téléphone : %s (%s)" % (name, human_size(length)))
        got = 0
        try:
            with open(tmp, "wb") as f:
                while got < length:
                    chunk = self.rfile.read(min(1024 * 1024, length - got))
                    if not chunk:
                        break
                    f.write(chunk)
                    got += len(chunk)
            if got < length:
                raise IOError("envoi coupé")
            os.replace(tmp, dest)
        except Exception as e:
            try:
                os.remove(tmp)
            except Exception:
                pass
            self.app.event("Envoi raté : %s (%s)" % (name, e))
            try:
                return self._send_json({"error": "coupé"}, 500)
            except Exception:
                return
        self.app.event("Reçu : " + os.path.relpath(dest, root))
        lib = self.app.library
        lib.scan()
        self.app.refresh_stats()
        vid = next((k for k, v in lib.media.items() if os.path.abspath(v) == os.path.abspath(dest)), "")
        return self._send_json({"ok": True, "id": vid, "path": os.path.relpath(dest, root)})

    def _enhance(self, what, q):
        """petit outil « mets ta vidéo ici » de l'appli PC"""
        en = self.app.enhancer
        n = int(self.headers.get("Content-Length") or 0)
        if what == "status":
            if n:
                self.rfile.read(n)
            items = [{"name": os.path.basename(it.get("label") or p), "state": it["state"], "pct": it["pct"],
                      "out": it.get("out", ""), "msg": it.get("msg", "")} for p, it in list(en.items.items())]
            return self._send_json({"items": items, "folder": self.app.cfg.get("enhance_out") or self.app.cfg["folder"]})
        if what == "cancel":
            en.cancel()
            return self._send_json({"ok": True})
        if what == "folder":
            if self.app.on_pick_folder:
                self.app.on_pick_folder()
            return self._send_json({"ok": True})
        if what == "upload":
            name = os.path.basename((q.get("name") or ["video.mp4"])[0])[:150] or "video.mp4"
            if not is_video(name):
                return self._send_json({"error": "Ce fichier n'est pas une vidéo."}, 400)
            d = os.path.join(self.app.library.cache_dir, "a_ameliorer")
            os.makedirs(d, exist_ok=True)
            dest = os.path.join(d, "%d_%s" % (int(time.time() * 1000), name))
            left = n
            try:
                with open(dest, "wb") as f:
                    while left > 0:
                        b = self.rfile.read(min(1 << 20, left))
                        if not b:
                            break
                        f.write(b)
                        left -= len(b)
            except Exception:
                left = 1
            if left:
                try:
                    os.remove(dest)
                except OSError:
                    pass
                return self._send_json({"error": "envoi interrompu"}, 400)
            out = self.app.cfg.get("enhance_out") or self.app.cfg["folder"]
            en.add([dest], out, (q.get("hd") or ["1"])[0] == "1", (q.get("f60") or ["1"])[0] == "1", temp=True, label=name)
            return self._send_json({"ok": True})
        return self._send_json({"error": "?"}, 404)

    def _send_live(self, vid, query):
        if self.app.upscaler:
            self.app.upscaler.prio.add(vid)
        """lecture immédiate d'un format que le navigateur ne lit pas (mkv, avi, HEVC…) :
        ffmpeg convertit pendant que tu regardes."""
        p = self.app.library.media.get(vid)
        ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        if not p or not ffmpeg:
            return self._send_json({"error": "ffmpeg"}, 404)
        try:
            t = max(0.0, float((query.get("t") or ["0"])[0]))
        except ValueError:
            t = 0.0
        codec, inf = "", {}
        try:
            inf = probe_cached(self.app.upscaler, ffprobe, ff_source(p)) if self.app.upscaler and not str(p).startswith(("http://", "https://")) else \
                (self.app.upscaler.probe(ffprobe, ff_source(p)) if self.app.upscaler else {})
            codec = inf.get("codec", "")
        except Exception:
            pass
        lm = getattr(self.app, "light", None)
        lf = lm.file(vid, p) if lm else None
        if lf and lm.is_fix(vid):
            p, inf, codec = lf, {}, "h264"          # copie réparée prête : on part d'elle (rapide, image propre)
        inter = inf.get("fo") in ("tt", "bb", "tb", "bt")
        if (query.get("fix") or [""])[0] == "1" and not (lf and lm.is_fix(vid)):
            codec = "x"                               # le téléphone a vu l'image se figer : on réencode quoi qu'il arrive
            if lm and not str(p).startswith(("http://", "https://")):
                lm.want_fix(vid, force=True)
        if inter or (inf.get("pix") or "yuv420p") not in ("yuv420p", "yuvj420p"):
            codec = "x"                               # pas de copie directe : il faut réencoder
        up = self.app.upscaler
        try:
            q = int((query.get("q") or ["0"])[0])
        except ValueError:
            q = 0
        vf = []
        if q in (2160, 1440, 1080, 720, 480, 360):
            vf = ["-vf", ("yadif=0:-1:1," if inter else "") + "scale=-2:%d:flags=lanczos,format=yuv420p" % q]
        elif inter:
            vf = ["-vf", "yadif=0:-1:1,format=yuv420p"]   # vieil enregistrement télé : image désentrelacée
        # qualité « comme l'original » : avant, la carte graphique était bridée à ~2 Mb/s (image pleine de pâtés)
        copy = (query.get("copy") or ["0"])[0] == "1"
        if codec == "h264" and not vf:
            venc = ["-c:v", "copy"]
        elif copy and codec == "hevc" and not vf:
            venc = ["-c:v", "copy", "-tag:v", "hvc1"]      # le lecteur sait lire le HEVC : image d'origine, comme VLC
        elif up and up.hw == "h264_nvenc":
            venc = ["-c:v", "h264_nvenc", "-preset", "p5", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0",
                    "-maxrate", "25M", "-bufsize", "50M", "-spatial-aq", "1", "-aq-strength", "8", "-pix_fmt", "yuv420p"]
        elif up and up.hw == "h264_amf":
            venc = ["-c:v", "h264_amf", "-quality", "balanced", "-rc", "cqp", "-qp_i", "18", "-qp_p", "20", "-qp_b", "22",
                    "-pix_fmt", "yuv420p"]
        else:
            venc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-tune", "film", "-pix_fmt", "yuv420p"]
        cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", "%.2f" % t, "-i", ff_source(p), "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(p)] + vf + venc + [
            "-af", "aresample=async=1:first_pts=0,alimiter=limit=0.97:level=false", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof", "pipe:1"]
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=NO_WINDOW)
        except Exception:
            return self._send_json({"error": "ffmpeg"}, 500)
        self.send_response(200)
        self.send_header("Content-Type", "video/mp4")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Connection", "close")
        self.end_headers()
        self.close_connection = True
        self.app.sending[p] = self.app.sending.get(p, 0) + 1
        try:
            while True:
                b = proc.stdout.read(256 * 1024)
                if not b:
                    break
                self.wfile.write(b)
        except Exception:
            pass
        finally:
            try:
                proc.kill()
            except Exception:
                pass
            self.app.sending[p] -= 1
            if self.app.sending[p] <= 0:
                del self.app.sending[p]

    def _send_file(self, path, ctype, label):
        size = os.path.getsize(path)
        start, end, status = 0, size - 1, 200
        rng = self.headers.get("Range")
        if rng:
            m = re.match(r"bytes=(\d*)-(\d*)", rng.strip())
            if m:
                s, e = m.groups()
                if s == "" and e:
                    start = max(0, size - int(e))
                else:
                    start = int(s or 0)
                    if e:
                        end = min(int(e), size - 1)
                status = 206
        if start >= size or end < start:
            self.send_response(416)
            self.send_header("Content-Range", "bytes */%d" % size)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        length = end - start + 1
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(length))
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        with _SEND_LOCK:
            self.app.sending[path] = self.app.sending.get(path, 0) + 1
        try:
            return self._send_file_body(path, start, length, label)
        finally:
            with _SEND_LOCK:
                n = self.app.sending.get(path, 1) - 1
                if n <= 0:
                    self.app.sending.pop(path, None)
                else:
                    self.app.sending[path] = n

    def _send_file_body(self, path, start, length, label):
        if label and start == 0:
            self.app.event("Envoi au téléphone : " + label)
        try:
            self.wfile.flush()
        except Exception:
            pass
        with open(path, "rb") as f:
            left = length
            pos = start
            sock = self.connection
            # par Internet : passe par l'envoi de ta box (seulement les films : les affiches ne sont jamais freinées)
            far = net_far(self) and getattr(self, "_stream", None) is not None
            # par Internet : envoi par morceaux, dans la part de connexion de FLIXORA (et plus doux pendant un jeu)
            first = 6 * 1024 * 1024 if pos < 8 * 1024 * 1024 else 2 * 1024 * 1024   # début du film ou saut : passe devant
            while left > 0 and far and (GAME["on"] or net_cap() > 0):
                t0 = time.time()
                if first > 0:
                    first -= min(256 * 1024, left)
                else:
                    net_wait(min(256 * 1024, left))
                chunk = f.read(min(256 * 1024, left)) if f.seek(pos) is not None else b""
                if not chunk:
                    break
                self.wfile.write(chunk)
                n = len(chunk)
                pos += n
                left -= n
                self.app.tx_bytes += n
                st = getattr(self, "_stream", None)
                if st is not None:
                    st["bytes"] += n
                    st["last"] = time.time()
                if GAME["on"]:
                    wait = n / float(GAME_RATE) - (time.time() - t0)
                    if wait > 0:
                        time.sleep(wait)
            # envoi direct par le système (sans recopier le film en mémoire) : plus rapide, moins de processeur
            while left > 0 and getattr(sock, "sendfile", None):
                try:
                    n = sock.sendfile(f, pos, min(8 * 1024 * 1024, left))
                except (ConnectionError, BrokenPipeError, socket.timeout):
                    raise
                except Exception:
                    break                                  # pas possible ici : on continue à l'ancienne
                if not n:
                    break
                pos += n
                left -= n
                self.app.tx_bytes += n
                st = getattr(self, "_stream", None)
                if st is not None:
                    st["bytes"] += n
                    st["last"] = time.time()
            f.seek(pos)
            while left > 0:
                chunk = f.read(min(1024 * 1024, left))
                if not chunk:
                    break
                self.wfile.write(chunk)
                left -= len(chunk)
                self.app.tx_bytes += len(chunk)
                st = getattr(self, "_stream", None)
                if st is not None:
                    st["bytes"] += len(chunk)
                    st["last"] = time.time()


class Upscaler:
    """
    Programme d'amélioration intégré à FLIXORA PC (tout seul, en arrière-plan, une fois pour toutes) :
      • ffmpeg s'installe tout seul s'il manque ;
      • les vidéos en dessous de la qualité choisie passent en 1080p (ou 4K) : nettoyage du bruit
        adapté à la source, agrandissement lanczos, netteté adaptative ;
      • option 60 images/s : images intermédiaires calculées (interpolation de mouvement) ;
      • TURBO : encodage par la carte graphique (NVIDIA / Intel / AMD) si elle existe,
        et plusieurs vidéos en même temps ;
      • les vidéos déjà en 4K restent en 4K ; les .mkv / .avi passent en .mp4 (lu partout).
    Le résultat reste pour toujours : la liste est gardée dans le cache et les originaux
    sont rangés dans « FLIXORA originaux ». Les mises à jour de FLIXORA n'y touchent pas.
    """

    def __init__(self, server):
        self.server = server
        self.status = ""
        self.jobs = {}            # nom -> pourcentage
        self.procs = []
        self.lock = threading.RLock()
        self.wake = threading.Event()
        self.warned = False
        self.install_tried = False
        self.hw = None            # encodeur carte graphique trouvé (ou "")
        self.has_cas = None
        self.total = 0
        self.finished = 0
        self.heights = self._load_json("hauteurs.json")
        self.phone = self._load_json("telephone.json")     # vid -> {"path", "size"} (copie 1080p pour le téléphone)
        self.ai = None            # chemin du moteur IA (Real-ESRGAN), "" s'il ne marche pas
        self.ai_lock = threading.Semaphore(1)
        self.ai_tried = False
        self.prio = set()          # vidéos que tu viens d'ouvrir : réparées en premier
        self.busy = set()          # fichiers en cours de traitement
        self.fixing = {}           # réparations immédiates demandées par le téléphone
        threading.Thread(target=self._loop, daemon=True).start()

    # ---------------------------------------------------------- réglages
    @property
    def enabled(self):
        return self.server.cfg.get("sonfix", True)

    @property
    def upscale_on(self):
        return False     # amélioration automatique de l'image retirée

    @property
    def target(self):
        return 1080 if self.server.cfg.get("upscale_target", 2160) == 1080 else 2160

    @property
    def want60(self):
        return self.server.cfg.get("fps60", True)

    @property
    def turbo(self):
        return self.server.cfg.get("turbo", True)

    @property
    def use_ai(self):
        return self.server.cfg.get("ia", True)

    @property
    def ai_all(self):
        return self.server.cfg.get("ia_all", False)

    # ---------------------------------------------------------- fichiers de suivi
    def _load_json(self, name):
        try:
            with open(os.path.join(self.server.library.cache_dir, name), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_json(self, name, d):
        try:
            p = os.path.join(self.server.library.cache_dir, name)
            with open(p + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(p + ".tmp", p)
        except Exception:
            pass

    def _load_done(self):
        return self._load_json("ameliorees.json")

    def _save_done(self, d):
        self._save_json("ameliorees.json", d)

    def originals_dir(self):
        return os.path.join(os.path.dirname(os.path.abspath(self.server.cfg["folder"])), "FLIXORA originaux")

    def quality_of(self, rel):
        return self.heights.get(rel.replace("\\", "/"))

    # ---------------------------------------------------------- outils
    def probe(self, ffprobe, path):
        out = subprocess.run([ffprobe, "-v", "error", "-select_streams", "v:0", "-show_entries",
                              "stream=width,height,codec_name,pix_fmt,profile,field_order,avg_frame_rate,r_frame_rate,bit_rate:format=duration,bit_rate", "-of", "json", path],
                             capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW).stdout
        d = json.loads(out or "{}")
        st = (d.get("streams") or [{}])[0]

        def rate(s):
            try:
                a, b = (s or "0/1").split("/")
                return float(a) / float(b) if float(b) else 0.0
            except Exception:
                return 0.0
        fps = rate(st.get("avg_frame_rate")) or rate(st.get("r_frame_rate"))
        fmt = d.get("format") or {}
        try:
            br = int(st.get("bit_rate") or fmt.get("bit_rate") or 0)
        except ValueError:
            br = 0
        ac = ""
        try:
            ao = subprocess.run([ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=codec_name",
                                 "-of", "csv=p=0", path], capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW).stdout
            ac = (ao or "").strip().splitlines()[0].split(",")[0].strip() if (ao or "").strip() else ""
        except Exception:
            pass
        # MP4 « fragmenté » (souvent les fichiers WEB) : le téléphone ne peut pas avancer dedans
        frag = False
        if path.lower().endswith((".mp4", ".m4v")):
            try:
                with open(path, "rb") as f:
                    head = f.read(4 * 1024 * 1024)
                frag = b"mvex" in head or b"moof" in head
            except Exception:
                pass
        return {"h": int(st.get("height") or 0), "w": int(st.get("width") or 0), "fps": round(fps, 2),
                "dur": float(fmt.get("duration") or 0), "codec": st.get("codec_name") or "", "br": br, "ac": ac,
                "pix": st.get("pix_fmt") or "", "frag": frag, "fo": st.get("field_order") or ""}

    def _auto_install(self):
        """installe ffmpeg tout seul (winget, sans fenêtre)"""
        if self.install_tried or not IS_WIN:
            return
        self.install_tried = True
        self.server.event("Qualité : installation automatique de ffmpeg (une seule fois, 1 à 3 minutes)…")
        self.status = "Installation de ffmpeg…"
        try:
            subprocess.run(["winget", "install", "--id", "Gyan.FFmpeg", "-e", "--silent",
                            "--accept-source-agreements", "--accept-package-agreements"],
                           capture_output=True, timeout=900, creationflags=NO_WINDOW)
        except Exception as e:
            self.server.event("Installation automatique de ffmpeg impossible (%s) : clique sur « Installer ffmpeg »." % str(e)[:60])
        if find_tool("ffmpeg"):
            self.server.event("✓ ffmpeg installé : l'amélioration démarre.")

    AI_URL = "https://github.com/xinntao/Real-ESRGAN/releases/download/v0.2.5.0/realesrgan-ncnn-vulkan-20220424-windows.zip"
    AI_SHA = "abc02804e17982a3be33675e4d471e91ea374e65b70167abc09e31acb412802d"

    def ai_dir(self):
        return os.path.join(os.path.dirname(os.path.abspath(self.server.cfg["folder"])), "FLIXORA moteur IA")

    def _ensure_ai(self, ffmpeg):
        """installe et teste le moteur IA Real-ESRGAN (gratuit, utilise la carte graphique)"""
        if self.ai is not None or not IS_WIN or not self.use_ai:
            return
        d = self.ai_dir()
        exe = os.path.join(d, "realesrgan-ncnn-vulkan.exe")
        if not os.path.isfile(exe):
            if self.ai_tried:
                return
            self.ai_tried = True
            self.server.event("IA : téléchargement du moteur d'amélioration (45 Mo, une seule fois)…")
            self.status = "Téléchargement du moteur IA…"
            try:
                import zipfile, io
                req = urllib.request.Request(self.AI_URL, headers={"User-Agent": "FLIXORA"})
                with urllib.request.urlopen(req, timeout=180) as r:
                    data = r.read()
                if hashlib.sha256(data).hexdigest() != self.AI_SHA:
                    self.server.event("IA : fichier téléchargé incorrect, ignoré par sécurité.")
                    self.ai = ""
                    return
                os.makedirs(os.path.join(d, "models"), exist_ok=True)
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    for n in z.namelist():
                        base = os.path.basename(n)
                        if not base:
                            continue
                        if base in ("realesrgan-ncnn-vulkan.exe", "vcomp140.dll") or base.startswith("realesr-animevideov3"):
                            dest = os.path.join(d, "models", base) if "/models/" in "/" + n else os.path.join(d, base)
                            with open(dest, "wb") as f:
                                f.write(z.read(n))
            except Exception as e:
                self.server.event("IA : téléchargement impossible (%s). Amélioration classique utilisée." % str(e)[:60])
                self.ai = ""
                return
        # petit test : une image 64x64
        t = os.path.join(d, "test")
        os.makedirs(t, exist_ok=True)
        try:
            subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=64x64:d=0.04",
                            "-frames:v", "1", os.path.join(t, "a.png")], capture_output=True, timeout=30, creationflags=NO_WINDOW)
            r = subprocess.run([exe, "-i", os.path.join(t, "a.png"), "-o", os.path.join(t, "b.png"),
                                "-n", "realesr-animevideov3", "-s", "2", "-m", os.path.join(d, "models")],
                               capture_output=True, timeout=120, creationflags=NO_WINDOW, cwd=d)
            ok = r.returncode == 0 and os.path.isfile(os.path.join(t, "b.png"))
        except OSError as e:
            ok = False
            if getattr(e, "winerror", 0) in (4551, 4556, 1260, 5):
                self.server.event("IA : Windows (Contrôle intelligent des applications) bloque le moteur IA. "
                                  "Amélioration classique utilisée.")
        except Exception:
            ok = False
        shutil.rmtree(t, ignore_errors=True)
        if ok:
            self.ai = exe
            self.server.event("✓ IA prête : les dessins animés seront redessinés en haute définition.")
        else:
            self.ai = ""
            self.server.event("IA : le moteur ne démarre pas sur ce PC (carte graphique sans Vulkan ?). Amélioration classique utilisée.")

    def _anim_ids(self):
        out = set()
        try:
            for it in self.server.library.catalog.get("items", []):
                g = " ".join(it.get("genres") or []).lower() + " " + (it.get("title") or "").lower()
                if any(k in g for k in ("anim", "dessin", "cartoon", "manga", "anime", "kids", "enfant", "jeunesse")):
                    vids = [it["id"]] + [e["id"] for s_ in it.get("seasons") or [] for e in s_.get("episodes") or []]
                    out.update(vids)
        except Exception:
            pass
        return out

    def _original_for(self, path):
        """l'original rangé dans « FLIXORA originaux » (pour repartir de la meilleure source)"""
        rel = self.server.library.rel(path).replace("\\", "/")
        stem = os.path.splitext(os.path.join(self.originals_dir(), rel))[0]
        folder = os.path.dirname(stem)
        if not os.path.isdir(folder):
            return None
        b = os.path.basename(stem)
        for n in os.listdir(folder):
            if os.path.splitext(n)[0] == b and n.lower().endswith(VIDEO_EXT):
                return os.path.join(folder, n)
        return None

    def phone_catalog(self, cat):
        """le téléphone reçoit la version 1080p (plus légère) des vidéos passées en 4K,
        et la copie réparée des vidéos qu'il lit mal (vieille télé entrelacée…) : téléchargements compris"""
        lm = getattr(self.server, "light", None)
        fixes = {v: d for v, d in (lm.data.items() if lm else []) if d.get("fix") and d.get("path") and os.path.isfile(d["path"])}
        if not self.phone and not fixes:
            return cat
        cat = json.loads(json.dumps(cat))

        def fix(e):
            fx = fixes.get(e.get("id"))
            if fx and lm.file(e["id"], self.server.library.media.get(e["id"]) or ""):
                e["size"], e["ext"] = os.path.getsize(fx["path"]), "mp4"
                return
            ph = self.phone.get(e.get("id"))
            if ph and os.path.isfile(ph["path"]):
                e["size"], e["ext"], e["q"] = ph["size"], "mp4", 1080
        for it in cat.get("items", []):
            fix(it)
            for s_ in it.get("seasons") or []:
                for e in s_.get("episodes") or []:
                    fix(e)
        return cat

    def phone_file(self, vid):
        ph = self.phone.get(vid)
        return ph["path"] if ph and os.path.isfile(ph["path"]) else None

    def _detect(self, ffmpeg):
        """cherche l'encodeur de la carte graphique le plus rapide qui marche vraiment"""
        if self.hw is not None:
            return
        try:
            filt = subprocess.run([ffmpeg, "-hide_banner", "-filters"], capture_output=True, text=True,
                                  timeout=30, creationflags=NO_WINDOW).stdout
            self.has_cas = " cas " in filt
            self.has_mi = " minterpolate " in filt
            self.has_deblock = " deblock " in filt
        except Exception:
            self.has_cas, self.has_mi, self.has_deblock = False, True, False
        self.hw = ""
        for enc, name in (("h264_nvenc", "NVIDIA"), ("h264_qsv", "Intel"), ("h264_amf", "AMD")):
            try:
                r = subprocess.run([ffmpeg, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                                    "color=black:s=1920x1080:d=0.3", "-vf", "format=nv12" if enc == "h264_qsv" else "format=yuv420p",
                                    "-c:v", enc, "-f", "null", "-"],
                                   capture_output=True, timeout=40, creationflags=NO_WINDOW)
                if r.returncode == 0:
                    self.hw = enc
                    self.server.event("TURBO : carte graphique %s trouvée, encodage beaucoup plus rapide." % name)
                    return
            except Exception:
                pass
        self.server.event("TURBO : pas de carte graphique compatible, FLIXORA utilise tous les cœurs du processeur.")

    # ---------------------------------------------------------- boucle
    def _loop(self):
        time.sleep(15)
        while True:
            try:
                if self.enabled:
                    self.did = 0
                    self._one_pass()
                    if self.did:
                        time.sleep(3)
                        continue       # on enchaîne tout de suite (ex : son réparé, puis amélioration)
            except Exception as e:
                self.server.event("Amélioration : erreur (%s)" % str(e)[:100])
            self.wake.wait(120)
            self.wake.clear()

    def _needs(self, info, ext, vid=None, anim=()):
        if ext in AUDIO_EXT:
            return None          # la musique reste telle quelle
        h, fps = info.get("h", 0), info.get("fps", 0)
        if h == 0:
            return None
        if not self.upscale_on:
            # seulement le son (et le format MP4) : l'image reste exactement la même
            if info.get("ac", "") not in ("", "aac", "mp3") or ext not in (".mp4", ".m4v") or info.get("frag"):
                return {"up": False, "interp": False, "remux": True}
            return None
        up = h < self.target - 40
        if info.get("mine") and not up and not (self.want60 and 0 < fps < 47):
            return None
        interp = self.want60 and 0 < fps < 47 and h <= 1100 and getattr(self, "has_mi", True)
        badaudio = info.get("ac", "") not in ("", "aac", "mp3")
        remux = ext not in (".mp4", ".m4v") or badaudio
        if remux:
            # d'abord la réparation rapide (MP4 + son AAC, quelques minutes) ; l'amélioration suit au tour suivant
            return {"up": False, "interp": False, "remux": True}
        if up or interp:
            ai = bool(up and self.ai and h < 1000 and (vid in anim or self.ai_all))
            return {"up": up, "interp": interp, "ai": ai, "anim": vid in anim}
        if remux:
            return {"up": False, "interp": False, "remux": True}
        return None

    def settings_key(self):
        return "v3|%d|%d|%d" % (self.target, 1 if self.want60 else 0, 1 if (self.ai and self.use_ai) else 0)

    def _one_pass(self):
        ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        if not ffmpeg or not ffprobe:
            self._auto_install()
            ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        if not ffmpeg or not ffprobe:
            if not self.warned:
                self.warned = True
                self.server.event("Amélioration : il faut ffmpeg (bouton « Installer ffmpeg »).")
            self.status = "ffmpeg manquant"
            return
        self._detect(ffmpeg)
        if self.upscale_on:
            self._ensure_ai(ffmpeg)
        anim = self._anim_ids()
        lib = self.server.library
        done = self._load_done()
        todo = []
        changed = False
        main_root = os.path.abspath(lib.folder).rstrip("\\/") + os.sep
        for vid, path in list(lib.media.items()):
            # seulement le dossier principal : jamais les dossiers en plus, les sites ni les autres serveurs
            if path.startswith(("http://", "https://")) or not os.path.abspath(path).startswith(main_root):
                continue
            try:
                st = os.stat(path)
            except OSError:
                continue
            rel = lib.rel(path).replace("\\", "/")
            key = "%s|%d|%d" % (lib.rel(path), st.st_size, int(st.st_mtime))
            d = done.get(key)
            if d in ("illisible",):
                continue
            if isinstance(d, dict) and d.get("fail") == self.settings_key():
                continue
            mine = isinstance(d, dict) and d.get("mine")
            if (time.time() - st.st_mtime < 120 and not mine) or path in self.server.sending:
                continue
            if isinstance(d, dict) and "h" in d and "ac" in d and "frag" in d and "," not in str(d.get("ac")):
                info = d
            else:
                try:
                    info = self.probe(ffprobe, path)
                except Exception:
                    done[key] = "illisible"
                    changed = True
                    continue
                done[key] = {"h": info["h"], "fps": info["fps"], "dur": info["dur"], "codec": info["codec"],
                             "ac": info.get("ac", ""), "br": info.get("br", 0), "w": info.get("w", 0), "frag": info.get("frag", False),
                             "mine": isinstance(d, dict) and d.get("mine", False)}
                changed = True
            if self.heights.get(rel) != [info["h"], info["fps"], info.get("ac", "")]:
                self.heights[rel] = [info["h"], info["fps"], info.get("ac", "")]
                changed = True
            need = self._needs(info, os.path.splitext(path)[1].lower(), vid, anim)
            if need:
                todo.append((vid, path, info, need, key))
            elif self.phone.get(vid) and self.phone[vid].get("v") != 2:
                todo.append((vid, path, info, {"phone": True}, key))     # ancienne copie téléphone moins belle : refaite
            elif self.upscale_on and info.get("mine") and info.get("h", 0) > 1100 and not self.phone_file(vid):
                todo.append((vid, path, info, {"phone": True}, key))
        if changed:
            with self.lock:
                self._save_done(done)
                self._save_json("hauteurs.json", self.heights)
        if not todo:
            self.status = ""
            self.total = self.finished = 0
            return
        # petites vidéos d'abord : tu vois le résultat plus vite
        todo.sort(key=lambda t: (0 if t[3].get("remux") else 1, (t[2].get("dur") or 0) * (2 if t[3].get("interp") else 1)))
        self.total, self.finished = len(todo), 0
        self.did = len(todo)
        workers = 1
        if self.turbo:
            cores = os.cpu_count() or 4
            workers = 2 if self.hw else max(1, min(3, cores // 6))
            if any(t[3].get("interp") for t in todo):
                workers = max(workers, min(4, max(1, cores // 4)))   # l'interpolation ne prend qu'un cœur chacune
        self.server.event("Amélioration : %d vidéo(s) à traiter%s." % (len(todo), (" — TURBO x%d" % workers) if workers > 1 else ""))
        queue_ = list(todo)
        qlock = threading.Lock()

        def worker():
            while self.enabled:
                with qlock:
                    if not queue_:
                        return
                    k = next((i for i, j in enumerate(queue_) if j[0] in self.prio), 0)
                    job = queue_.pop(k)
                self._do(ffmpeg, *job)
                with qlock:
                    self.finished += 1
        ts = [threading.Thread(target=worker, daemon=True) for _ in range(workers)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.jobs.clear()
        self.status = ""
        self.server.event("✓ Amélioration terminée : %d vidéo(s)." % self.finished)

    def _do(self, ffmpeg, vid, path, info, need, key):
        with self.lock:
            if path in self.busy:
                return
            self.busy.add(path)
        try:
            self._do2(ffmpeg, vid, path, info, need, key)
        finally:
            self.busy.discard(path)

    def fix_now(self, vid):
        """réparation immédiate du son d'une vidéo (le téléphone attend) : {state, pct}"""
        st = self.fixing.get(vid)
        if st and st["state"] == "working":
            return st
        lib = self.server.library
        path = lib.media.get(vid)
        ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        if not path or not ffmpeg or not ffprobe:
            return {"state": "error", "msg": "ffmpeg manquant" if path else "vidéo introuvable"}
        try:
            info = self.probe(ffprobe, path)
        except Exception:
            return {"state": "error", "msg": "vidéo illisible"}
        need = self._needs(dict(info, mine=False), os.path.splitext(path)[1].lower())
        if not need or not need.get("remux"):
            # le téléphone a échoué : un fichier H.264 « compatible » est bon, un HEVC n'a peut-être pas été décodé
            if (self.phone_ok(info) and info.get("codec") == "h264") or self.phone_file(vid):
                self.fixing.pop(vid, None)
                return {"state": "ok"}
            # image trop lourde pour un téléphone (4K, HEVC, 10 bits…) : version téléphone tout de suite
            need = {"phone": True}
        if path in self.busy:
            n = os.path.basename(path)
            return {"state": "working", "pct": self.jobs.get(n, 0)}
        st = {"state": "working", "pct": 0}
        self.fixing[vid] = st
        self._detect(ffmpeg)

        def run():
            name = os.path.basename(path)
            try:
                if need.get("phone"):
                    with self.lock:
                        self.busy.add(path)
                    try:
                        self._make_phone(ffmpeg, vid, path, fast=True)
                    finally:
                        self.busy.discard(path)
                    st["state"] = "ok" if self.phone_file(vid) else "error"
                    if st["state"] == "error":
                        st["msg"] = "conversion pour téléphone impossible"
                    return
                self._do(ffmpeg, vid, path, info, need, "")
                np_ = lib.media.get(vid)
                ac = self.probe(ffprobe, np_).get("ac", "") if np_ and os.path.isfile(np_) else ""
                st["state"] = "ok" if ac in ("aac", "mp3", "") else "error"
            except Exception as e:
                st["state"] = "error"
                st["msg"] = str(e)[:80]

        def watch():
            name = os.path.basename(path)
            while st["state"] == "working":
                st["pct"] = self.jobs.get(name, self.jobs.get(name + " (téléphone)", st["pct"]))
                time.sleep(1)
        threading.Thread(target=run, daemon=True).start()
        threading.Thread(target=watch, daemon=True).start()
        self.server.event("Réparation immédiate du son demandée par le téléphone : %s" % os.path.basename(path))
        return st

    def _do2(self, ffmpeg, vid, path, info, need, key):
        if need.get("phone"):
            self._make_phone(ffmpeg, vid, path)
            return
        ok = self._encode(ffmpeg, path, vid, info, need)
        if ok and (self.target if need.get("up") else info["h"]) > 1100:
            self._make_phone(ffmpeg, vid, ok)
        lib = self.server.library
        with self.lock:
            done = self._load_done()
            if ok:
                try:
                    nst = os.stat(ok)
                    nh = self.target if need.get("up") else info["h"]
                    nf = 60.0 if need.get("interp") else info["fps"]
                    done["%s|%d|%d" % (lib.rel(ok), nst.st_size, int(nst.st_mtime))] = {"h": nh, "fps": nf, "dur": info["dur"], "codec": "h264", "mine": True, "ac": "aac", "frag": False}
                    self.heights[lib.rel(ok).replace("\\", "/")] = [nh, nf, "aac"]
                    self._save_json("hauteurs.json", self.heights)
                except OSError:
                    pass
            else:
                d = done.get(key) if isinstance(done.get(key), dict) else {}
                d = dict(d, fail=self.settings_key())
                done[key] = d
            self._save_done(done)
            lib.scan()
            self.server.refresh_stats()

    def _hw_args(self, crf=19):
        hw = self.hw if self.turbo else ""
        if hw == "h264_nvenc":
            return ["-c:v", "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", str(crf), "-b:v", "0", "-bf", "3"]
        if hw == "h264_qsv":
            return ["-c:v", "h264_qsv", "-preset", "slow", "-global_quality", str(crf + 1)]
        if hw == "h264_amf":
            return ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", str(crf - 1), "-qp_p", str(crf + 1)]
        return ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-tune", "film"]

    def phone_ok(self, info):
        """True si un téléphone sait lire cette vidéo telle quelle"""
        # H.264 et HEVC (x265) en 1080p : les téléphones les lisent tels quels, image identique à VLC
        if info.get("codec") == "hevc":
            okv = info.get("pix", "yuv420p") in ("yuv420p", "yuvj420p", "yuv420p10le", "")
        else:
            okv = info.get("codec") == "h264" and info.get("pix", "yuv420p") in ("yuv420p", "yuvj420p", "")
        return (okv and info.get("h", 0) <= 1100 and info.get("fps", 0) <= 61
                and info.get("ac", "") in ("aac", "mp3", "ac3", "eac3", ""))

    def _make_phone(self, ffmpeg, vid, path, fast=False):
        """copie 1080p (H.264, lue par tous les téléphones) d'une vidéo 4K"""
        d = os.path.join(self.server.library.cache_dir, "telephone")
        os.makedirs(d, exist_ok=True)
        out = os.path.join(d, vid + ".v2.mp4")      # nom neuf : l'ancienne copie peut être en lecture
        tmp = out + ".tmp"
        name = os.path.basename(path)
        self.jobs[name + " (téléphone)"] = 0
        fmt = "format=nv12" if (self.turbo and self.hw == "h264_qsv") else "format=yuv420p"
        vf = "scale=-2:'min(1080,ih)':flags=lanczos," + fmt
        tail = ["-af", "aresample=async=1:first_pts=0,alimiter=limit=0.97:level=false", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", "-f", "mp4", tmp]
        head = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", path, "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(path), "-vf", vf]
        soft = ["-c:v", "libx264", "-preset", "veryfast" if fast else "medium", "-crf", "18", "-tune", "film", "-profile:v", "high", "-level", "4.2"]
        dur = self.probe_dur(path)
        ok = False
        try:
            src = self.probe(find_tool("ffprobe"), path)
        except Exception:
            src = {}
        if src.get("codec") == "h264" and src.get("h", 0) <= 1100 and src.get("pix", "") in ("yuv420p", "yuvj420p"):
            # image déjà lisible : on la garde telle quelle (aucune perte), seul le son est refait
            cp = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", path, "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(path), "-c:v", "copy"]
            ok = self._run(cp + tail, dur, name + " (téléphone)", force=True)
        if not ok and self.turbo and self.hw:
            ok = self._run(head + self._hw_args(18) + tail, dur, name + " (téléphone)", force=True)
        if not ok:
            if "nv12" in vf:
                head[head.index("-vf") + 1] = vf.replace("nv12", "yuv420p")
            ok = self._run(head + soft + tail, dur, name + " (téléphone)", force=True)
        self.jobs.pop(name + " (téléphone)", None)
        if ok:
            os.replace(tmp, out)
            with self.lock:
                old = (self.phone.get(vid) or {}).get("path")
                self.phone[vid] = {"path": out, "size": os.path.getsize(out), "v": 2}
                self._save_json("telephone.json", self.phone)
            if old and os.path.abspath(old) != os.path.abspath(out):
                try:
                    os.remove(old)
                except OSError:
                    pass       # encore en lecture : supprimée plus tard
            self.server.event("✓ Version téléphone (1080p) prête : %s" % name)
        else:
            try:
                os.remove(tmp)
            except OSError:
                pass

    def _soft(self):
        return ["-c:v", "libx264", "-preset", "medium", "-crf", "19", "-tune", "film"]

    def probe_dur(self, path):
        try:
            return self.probe(find_tool("ffprobe"), path)["dur"]
        except Exception:
            return 0

    def _run(self, cmd, duration, job, offset=0.0, span=1.0, force=False):
        """lance ffmpeg et suit l'avancement ; True si tout s'est bien passé"""
        low = 0x00004000 if IS_WIN else 0
        flags = NO_WINDOW | (0 if self.turbo else low)
        try:
            p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, creationflags=flags)
        except Exception:
            return False
        self.procs.append(p)
        for line in p.stdout:
            if line.startswith("out_time_ms=") and duration > 0:
                try:
                    f = int(line.split("=")[1]) / 1e6 / duration
                except ValueError:
                    continue
                self.jobs[job] = min(99, int((offset + f * span) * 100))
                self._update_status()
            if not self.enabled and not force:
                p.kill()
        rc = p.wait()
        if p in self.procs:
            self.procs.remove(p)
        return rc == 0 and os.path.isfile(cmd[-1]) and os.path.getsize(cmd[-1]) > 1024

    @property
    def bright(self):
        return self.server.cfg.get("visibilite", True)

    def _grade(self, anim=False):
        """image plus visible : ombres éclaircies, couleurs plus vives (pas pour les dessins animés)"""
        if not self.bright or anim:
            return []
        return ["curves=all='0/0 0.12/0.155 0.35/0.40 0.7/0.74 1/1'", "eq=saturation=1.12:contrast=1.04"]

    def _prefilters(self, info, need):
        """nettoyage avant agrandissement : bruit, blocs de compression"""
        h = info["h"]
        f = []
        px = max(1, info.get("w", h * 16 // 9) * h * max(1.0, info.get("fps") or 24))
        bpp = (info.get("br") or 0) / px
        if getattr(self, "has_deblock", False) and info.get("br") and bpp < 0.06:
            f.append("deblock=filter=strong:block=8" if bpp < 0.035 else "deblock=filter=weak:block=8")
        f.append("hqdn3d=2:1.6:6:6" if h <= 480 else "hqdn3d=1.4:1.2:5:5" if h <= 720 else "hqdn3d=1:1:4:4")
        return f

    def _encode_ai(self, ffmpeg, src, info, need, tmp, label):
        """IA : la vidéo est découpée en petits morceaux, chaque image est redessinée en haute
        définition par Real-ESRGAN (carte graphique), puis tout est recollé avec le son."""
        name = os.path.basename(src)
        work = os.path.join(self.server.library.cache_dir, "ia_travail", hashlib.sha1(src.encode("utf-8")).hexdigest()[:10])
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work, exist_ok=True)
        dur = info.get("dur") or 0
        if dur <= 0:
            return False
        h = info["h"]
        scale = 2 if h * 2 >= self.target else 3 if h * 3 >= self.target else 4
        fr = 60 if need.get("interp") else (info.get("fps") or 24)
        pre = self._prefilters(info, need)
        if need.get("interp"):
            pre.append("minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=fdiff:scd_threshold=8")
        amt = 0.35
        post = ",".join(self._grade(need.get("anim")) + [""]) + "scale=-2:%d:flags=lanczos+accurate_rnd+full_chroma_int,%s,%s" % (
            self.target, ("cas=%.2f" % amt) if self.has_cas else "unsharp=5:5:0.4:5:5:0.0",
            "format=nv12" if (self.turbo and self.hw == "h264_qsv") else "format=yuv420p")
        chunk = 8.0
        segs = []
        t, k = 0.0, 0
        self.jobs[name] = 0
        with self.ai_lock:
            while t < dur - 0.05:
                if not self.enabled:
                    shutil.rmtree(work, ignore_errors=True)
                    return False
                a, b = os.path.join(work, "a"), os.path.join(work, "b")
                shutil.rmtree(a, ignore_errors=True)
                shutil.rmtree(b, ignore_errors=True)
                os.makedirs(a)
                os.makedirs(b)
                ln = min(chunk, dur - t)
                r = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-ss", "%.3f" % t, "-t", "%.3f" % ln,
                                    "-i", src, "-map", "0:v:0", "-vf", ",".join(pre + ["fps=%g" % fr]),
                                    os.path.join(a, "%06d.png")], capture_output=True, creationflags=NO_WINDOW)
                if r.returncode != 0 or not os.listdir(a):
                    if t > 0 and not os.listdir(a):
                        break
                    shutil.rmtree(work, ignore_errors=True)
                    return False
                r = subprocess.run([self.ai, "-i", a, "-o", b, "-n", "realesr-animevideov3", "-s", str(scale),
                                    "-m", os.path.join(self.ai_dir(), "models"), "-f", "png"],
                                   capture_output=True, creationflags=NO_WINDOW, cwd=self.ai_dir())
                if r.returncode != 0 or len(os.listdir(b)) < len(os.listdir(a)):
                    shutil.rmtree(work, ignore_errors=True)
                    return False
                seg = os.path.join(work, "seg%05d.mp4" % k)
                ok = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-framerate", "%g" % fr,
                                     "-i", os.path.join(b, "%06d.png"), "-vf", post] + self._hw_args(18) + ["-an", seg],
                                    capture_output=True, creationflags=NO_WINDOW).returncode == 0
                if not ok:
                    ok = subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-framerate", "%g" % fr,
                                         "-i", os.path.join(b, "%06d.png"), "-vf", post.replace("format=nv12", "format=yuv420p")]
                                        + self._soft() + ["-an", seg], capture_output=True, creationflags=NO_WINDOW).returncode == 0
                if not ok:
                    shutil.rmtree(work, ignore_errors=True)
                    return False
                segs.append(seg)
                t += chunk
                k += 1
                self.jobs[name] = min(97, int(t / dur * 100))
                self._update_status()
                if k % 15 == 0:
                    self.server.event("IA : %s — %d %%" % (name, self.jobs[name]))
        shutil.rmtree(os.path.join(work, "a"), ignore_errors=True)
        shutil.rmtree(os.path.join(work, "b"), ignore_errors=True)
        lst = os.path.join(work, "liste.txt")
        with open(lst, "w", encoding="utf-8") as f:
            for sg in segs:
                f.write("file '%s'\n" % sg.replace("\\", "/").replace("'", "'\\''"))
        base = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-i", src,
                "-map", "0:v:0", "-map", "1:a?"]
        tail = ["-c:v", "copy", "-af", "aresample=async=1:first_pts=0,alimiter=limit=0.97:level=false", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", "-shortest", "-f", "mp4"]
        ok = subprocess.run(base + ["-map", "1:s?"] + tail + ["-c:s", "mov_text", tmp], capture_output=True, creationflags=NO_WINDOW).returncode == 0
        if not ok:
            ok = subprocess.run(base + tail + ["-sn", tmp], capture_output=True, creationflags=NO_WINDOW).returncode == 0
        shutil.rmtree(work, ignore_errors=True)
        return ok and os.path.isfile(tmp) and os.path.getsize(tmp) > 1024

    # ---------------------------------------------------------- encodage
    def _video_args(self, info, need):
        h = info["h"]
        if not need.get("up") and not need.get("interp"):
            return ["-c:v", "copy"] + (["-tag:v", "hvc1"] if info.get("codec") in ("hevc", "h265") else []), "Réparation : MP4 + son AAC"
        f = []
        if need.get("up"):
            # nettoyage adapté à la source : blocs de compression + bruit
            f += self._prefilters(info, need)
        if need.get("interp"):
            # 60 images/s : calcul des images intermédiaires (à la taille d'origine, c'est bien plus rapide)
            f.append("minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=fdiff:scd_threshold=8")
        f += self._grade(need.get("anim"))
        if need.get("up"):
            f.append("scale=-2:%d:flags=lanczos+accurate_rnd+full_chroma_int" % self.target)
            amt = 0.7 if h <= 480 else 0.55 if h <= 720 else 0.4
            f.append(("cas=%.2f" % amt) if self.has_cas else ("unsharp=5:5:%.2f:5:5:0.0" % (amt + 0.1)))
        hw = self.hw if self.turbo else ""
        f.append("format=nv12" if hw == "h264_qsv" else "format=yuv420p")
        vf = ",".join(f)
        big = self.target == 2160 and need.get("up")
        if hw == "h264_nvenc":
            enc = ["-c:v", "hevc_nvenc" if big else "h264_nvenc", "-preset", "p6", "-tune", "hq", "-rc", "vbr", "-cq", "19", "-b:v", "0",
                   "-spatial-aq", "1", "-temporal-aq", "1", "-bf", "3"]
        elif hw == "h264_qsv":
            enc = ["-c:v", "h264_qsv", "-preset", "slow", "-global_quality", "20", "-look_ahead", "1"]
        elif hw == "h264_amf":
            enc = ["-c:v", "h264_amf", "-quality", "quality", "-rc", "cqp", "-qp_i", "18", "-qp_p", "20", "-qp_b", "22"]
        else:
            enc = ["-c:v", "libx264", "-preset", "medium" if self.turbo else "slow", "-crf", "18", "-tune", "film",
                   "-profile:v", "high"]
        if big and hw == "h264_nvenc":
            enc += ["-tag:v", "hvc1"]
        what = []
        if need.get("up"):
            what.append("%s%dp → %s" % ("IA " if need.get("ai") else "", h, "4K" if self.target == 2160 else "1080p"))
        if need.get("interp"):
            what.append("%g → 60 images/s" % info["fps"])
        return ["-vf", vf] + enc, ", ".join(what)

    def _encode(self, ffmpeg, path, vid, info, need):
        name = os.path.basename(path)
        stem = os.path.splitext(path)[0]
        final = stem + ".mp4"
        tmp = stem + ".flixora-hq.tmp"
        # on repart toujours de l'original s'il est rangé (meilleure qualité possible)
        src = self._original_for(path) if info.get("mine") or True else None
        if src and os.path.abspath(src) != os.path.abspath(path):
            try:
                sinfo = self.probe(find_tool("ffprobe"), src)
                n2 = self._needs(sinfo, os.path.splitext(src)[1].lower(), vid, self._anim_ids())
                if n2:
                    info, need = sinfo, n2
            except Exception:
                src = None
        else:
            src = None
        source = src or path
        duration = info.get("dur") or 0
        video, label = self._video_args(info, need)
        if need.get("ai"):
            self.server.event("Amélioration IA : %s (%s)…" % (name, label))
            if self._encode_ai(ffmpeg, source, info, need, tmp, label):
                return self._install(path, source, tmp, final, stem, vid, name, label)
            self.server.event("IA impossible pour %s : amélioration classique à la place." % name)
            need = dict(need, ai=False)
            video, label = self._video_args(info, need)
        self.server.event("Amélioration : %s (%s)…" % (name, label))
        base = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", source, "-map", "0:v:0", "-map", "0:a?"]
        tail = ["-af", "aresample=async=1:first_pts=0,alimiter=limit=0.97:level=false", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart",
                "-progress", "pipe:1", "-nostats", "-f", "mp4"]
        attempts = [base + ["-map", "0:s?"] + video + tail + ["-c:s", "mov_text", tmp], base + video + tail + ["-sn", tmp]]
        if "-c:v" in video and video[video.index("-c:v") + 1] not in ("libx264", "copy"):
            # si la carte graphique refuse : même chose avec le processeur
            soft = video[:video.index("-c:v")] + ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-tune", "film"]
            soft = [x if not x.startswith("format=nv12") else x for x in soft]
            if "-vf" in soft:
                i = soft.index("-vf") + 1
                soft[i] = soft[i].replace("format=nv12", "format=yuv420p")
            attempts.append(base + soft + tail + ["-sn", tmp])
        low = 0x00004000 if IS_WIN else 0     # priorité « en dessous de la normale »
        flags = NO_WINDOW | (0 if self.turbo else low)
        self.jobs[name] = 0
        rc = 1
        for cmd in attempts:
            try:
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                     text=True, creationflags=flags)
                self.procs.append(p)
                last = -10
                for line in p.stdout:
                    if line.startswith("out_time_ms=") and duration > 0:
                        try:
                            pct = int(int(line.split("=")[1]) / 1e6 / duration * 100)
                        except ValueError:
                            continue
                        self.jobs[name] = min(99, pct)
                        self._update_status()
                        if pct >= last + 10:
                            last = pct - pct % 10
                            self.server.event("Amélioration : %s — %d %%" % (name, last))
                    if not self.enabled and not need.get("remux"):
                        p.kill()
                rc = p.wait()
                self.procs.remove(p)
            except Exception:
                rc = 1
            if rc == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 1024:
                break
            try:
                os.remove(tmp)
            except OSError:
                pass
            if not self.enabled and not need.get("remux"):
                break
        self.jobs.pop(name, None)
        self._update_status()
        if not (rc == 0 and os.path.isfile(tmp)):
            if self.enabled:
                self.server.event("Amélioration impossible pour %s (vidéo gardée telle quelle)" % name)
            return None
        return self._install(path, source, tmp, final, stem, vid, name, label)

    def _install(self, path, source, tmp, final, stem, vid, name, label):
        while path in self.server.sending:
            time.sleep(5)
        lib = self.server.library
        if not os.path.abspath(path).startswith(os.path.abspath(lib.folder).rstrip("\\/") + os.sep):
            try:
                os.remove(tmp)      # hors du dossier principal : on ne remplace jamais le film
            except OSError:
                pass
            return None
        old_rel = lib.rel(path).replace("\\", "/")
        dest_orig = os.path.join(self.originals_dir(), old_rel)
        with self.lock:
            os.makedirs(os.path.dirname(dest_orig), exist_ok=True)
            if os.path.abspath(source) != os.path.abspath(path):
                try:
                    os.remove(path)     # ancienne version améliorée : l'original est déjà rangé
                except OSError:
                    pass
            elif not os.path.exists(dest_orig):
                try:
                    shutil.move(path, dest_orig)
                except Exception as e:
                    self.server.event("Impossible de ranger l'original de %s (%s)" % (name, e))
                    os.remove(tmp)
                    return None
            else:
                try:
                    os.remove(path)     # l'original est déjà rangé (vidéo améliorée une 2e fois)
                except OSError:
                    pass
            if os.path.exists(final):
                final = stem + " (HD).mp4"
            os.replace(tmp, final)
            self.server.aliases[lib.rel(final).replace("\\", "/")] = vid
            self.server.save_aliases()
        self.server.event("✓ %s : %s (original dans « FLIXORA originaux »)" % (os.path.basename(final), label))
        return final

    def _update_status(self):
        if not self.jobs:
            self.status = ""
            return
        parts = ["%s %d %%" % (n if len(n) < 34 else n[:31] + "…", p) for n, p in list(self.jobs.items())]
        self.status = "%d/%d — %s" % (min(self.total, self.finished + 1), self.total, "  •  ".join(parts))

    def diagnose(self):
        """écrit dans le journal l'état de chaque vidéo : image, son, ce que FLIXORA va faire"""
        ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        ev = self.server.event
        if not ffmpeg or not ffprobe:
            ev("DIAGNOSTIC : ffmpeg n'est PAS installé → le son ne peut pas être réparé. Clique sur « Installer ffmpeg ».")
            return
        ev("DIAGNOSTIC : ffmpeg trouvé (%s)" % ffmpeg)
        lib = self.server.library
        bad = 0
        n = 0
        for vid, path in sorted(lib.media.items(), key=lambda kv: kv[1]):
            n += 1
            try:
                i = self.probe(ffprobe, path)
            except Exception as e:
                ev("  ✗ %s : illisible (%s)" % (os.path.basename(path), str(e)[:60]))
                bad += 1
                continue
            try:
                ch = subprocess.run([ffprobe, "-v", "error", "-select_streams", "a", "-show_entries",
                                     "stream=codec_name,channels:stream_tags=language", "-of", "csv=p=0", path],
                                    capture_output=True, text=True, timeout=30, creationflags=NO_WINDOW).stdout.strip().replace("\n", " | ")
            except Exception:
                ch = "?"
            ok = i.get("ac") in ("aac", "mp3") and path.lower().endswith((".mp4", ".m4v"))
            if not ok:
                bad += 1
            ev("  %s %s : image %s %dp %gi/s • son : %s%s" % (
                "✓" if ok else "✗", os.path.basename(path), i.get("codec", "?"), i.get("h", 0), i.get("fps", 0),
                ch or "AUCUN SON DANS LE FICHIER", "" if ok else "  → à réparer"))
        ev("DIAGNOSTIC : %d vidéo(s), %d à réparer (son ou format). La réparation passe en premier." % (n, bad))
        self.wake.set()

    def stop_all(self):
        for p in list(self.procs):
            try:
                p.kill()
            except Exception:
                pass


DAV_PRESETS = [
    # nom, adresse WebDAV, espace gratuit, taille max d'un fichier (0 = pas de limite), aide pour se connecter
    {"id": "koofr", "name": "Koofr", "url": "https://app.koofr.net/dav/Koofr", "free": "10 Go", "max": 0,
     "user": "Ton e-mail Koofr", "pwd": "Mot de passe d'application",
     "help": "Koofr demande un mot de passe spécial pour FLIXORA : Réglages → Mot de passe → « Générer un mot de passe d'application ».",
     "signup": "https://app.koofr.net/signup", "pwdpage": "https://app.koofr.net/app/admin/preferences/password"},
    {"id": "infini", "name": "InfiniCLOUD", "url": "", "free": "20 Go", "max": 0,
     "user": "Ton identifiant InfiniCLOUD", "pwd": "Apps Password",
     "help": "Sur « My Page » : active « Apps Connection ». Copie l'adresse WebDAV (…teracloud.jp/dav/), ton identifiant et l'Apps Password.",
     "signup": "https://infini-cloud.net/en/", "pwdpage": "https://infini-cloud.net/en/modules/mypage/usage/"},
    {"id": "yandex", "name": "Yandex Disk", "url": "https://webdav.yandex.com", "free": "5 Go", "max": 2 * 1000 ** 3,
     "user": "Ton identifiant Yandex", "pwd": "Mot de passe d'application",
     "help": "Yandex : Compte → Sécurité → Mots de passe d'application → « Fichiers (WebDAV) ». Fichiers limités à 2 Go : FLIXORA les réduit tout seul.",
     "signup": "https://disk.yandex.com", "pwdpage": "https://id.yandex.com/security/app-passwords"},
    {"id": "4shared", "name": "4shared", "url": "https://webdav.4shared.com", "free": "15 Go", "max": 2 * 1000 ** 3,
     "user": "Ton e-mail 4shared", "pwd": "Ton mot de passe 4shared",
     "help": "Fichiers limités à 2 Go : FLIXORA réduit tout seul les films trop gros (toujours en 1080p).",
     "signup": "https://www.4shared.com", "pwdpage": ""},
    {"id": "autre", "name": "Autre site", "url": "", "free": "", "max": 0,
     "user": "Identifiant", "pwd": "Mot de passe",
     "help": "N'importe quel site compatible WebDAV : colle son adresse https.", "signup": "", "pwdpage": ""},
]


def video_info(path):
    """durée (s), largeur, hauteur, codec vidéo, codec audio"""
    fp = find_tool("ffprobe")
    if not fp:
        return {}
    try:
        out = subprocess.run([fp, "-v", "error", "-show_entries", "format=duration:stream=codec_type,codec_name,width,height",
                              "-of", "json", path], capture_output=True, text=True, timeout=60, creationflags=NO_WINDOW).stdout
        d = json.loads(out or "{}")
    except Exception:
        return {}
    v = next((x for x in d.get("streams", []) if x.get("codec_type") == "video"), {})
    a = next((x for x in d.get("streams", []) if x.get("codec_type") == "audio"), {})
    try:
        dur = float((d.get("format") or {}).get("duration") or 0)
    except ValueError:
        dur = 0
    return {"dur": dur, "w": int(v.get("width") or 0), "h": int(v.get("height") or 0),
            "vc": v.get("codec_name", ""), "ac": a.get("codec_name", "")}


def make_1080p(src, dst, max_bytes=0, on_progress=None, stop=None):
    """copie en 1080p (H.264 + AAC, .mp4 lisible partout). L'original n'est jamais modifié.
    max_bytes : le fichier doit tenir sous cette taille (sites limités à 2 Go)."""
    ff = find_tool("ffmpeg")
    if not ff:
        raise RuntimeError("ffmpeg manque (Paramètres → Installer ffmpeg)")
    inf = video_info(src)
    dur = inf.get("dur") or 0
    vf = "scale=-2:'min(1080,ih)':flags=lanczos"
    cmd = [ff, "-y", "-loglevel", "error", "-progress", "pipe:1", "-nostats", "-i", src,
           "-map", "0:v:0", "-map", "0:a:%d?" % audio_pick(src), "-vf", vf, "-c:v", "libx264", "-preset", "veryfast",
           "-pix_fmt", "yuv420p", "-af", "aresample=async=1:first_pts=0,alimiter=limit=0.97:level=false", "-c:a", "aac", "-b:a", "160k", "-ac", "2", "-movflags", "+faststart"]
    if max_bytes and dur:
        kbps = int((max_bytes * 0.93 * 8 / dur - 160000) / 1000)
        kbps = max(600, min(kbps, 8000))
        cmd += ["-b:v", "%dk" % kbps, "-maxrate", "%dk" % int(kbps * 1.3), "-bufsize", "%dk" % (kbps * 2)]
    else:
        cmd += ["-crf", "21", "-maxrate", "9000k", "-bufsize", "18000k"]
    tmp = dst + ".part.mp4"
    proc = subprocess.Popen(cmd + [tmp], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, creationflags=NO_WINDOW)
    for line in proc.stdout:
        if stop and stop():
            proc.kill()
            break
        if line.startswith("out_time_us=") and dur and on_progress:
            try:
                on_progress(min(1.0, int(line.split("=")[1]) / 1e6 / dur))
            except ValueError:
                pass
    err = proc.stderr.read()
    proc.wait()
    if proc.returncode != 0 or not os.path.isfile(tmp) or os.path.getsize(tmp) == 0:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise RuntimeError("conversion 1080p impossible : " + (err or "arrêtée")[-120:])
    os.replace(tmp, dst)
    return dst


class UsbDrives:
    """clés USB et disques externes : retrouvés même si leur lettre change, ajoutés tout seuls
    s'ils contiennent un dossier FLIXORA, et les films apparaissent / disparaissent dès qu'on branche."""

    def __init__(self, server):
        self.server = server
        self.seen = None

    @staticmethod
    def drives():
        """{lettre: (numéro de série, nom, amovible)} — Windows seulement"""
        out = {}
        if not IS_WIN:
            return out
        import ctypes
        k32 = ctypes.windll.kernel32
        k32.SetErrorMode(1)                                     # pas de fenêtre « insérez un disque »
        mask = k32.GetLogicalDrives()
        for i in range(26):
            if not mask & (1 << i):
                continue
            root = "%s:\\" % chr(65 + i)
            t = k32.GetDriveTypeW(root)
            if t not in (2, 3):                                 # 2 = amovible, 3 = disque fixe (disque externe USB)
                continue
            name = ctypes.create_unicode_buffer(261)
            serial = ctypes.c_uint32()
            if not k32.GetVolumeInformationW(root, name, 261, ctypes.byref(serial), None, None, None, 0):
                continue
            out[root[0]] = ("%08X" % serial.value, name.value, t == 2)
        return out

    def describe(self, path):
        """numéro de série + chemin sans la lettre, pour reconnaître la clé partout"""
        d = self.drives()
        letter = os.path.splitdrive(os.path.abspath(path))[0][:1].upper()
        if letter in d:
            rel = os.path.splitdrive(os.path.abspath(path))[1].strip("\\/")
            return {"serial": d[letter][0], "label": d[letter][1], "rel": rel}
        return None

    def check(self):
        cfg = self.server.cfg
        d = self.drives()
        if not IS_WIN:
            return False
        changed = False
        lst = [os.path.normpath(str(f)) for f in (cfg.get("extra_folders") or [])]
        meta = cfg.setdefault("extra_meta", {})
        # 1) noter le numéro de série des dossiers déjà ajoutés
        for f in lst:
            if f not in meta and os.path.isdir(f):
                mt = self.describe(f)
                if mt:
                    meta[f] = mt
                    changed = True
        # 2) clé branchée avec une autre lettre : on la retrouve
        by_serial = {v[0]: k for k, v in d.items()}
        for i, f in enumerate(list(lst)):
            mt = meta.get(f)
            if os.path.isdir(f) or not mt or mt.get("serial") not in by_serial:
                continue
            new = os.path.normpath("%s:\\%s" % (by_serial[mt["serial"]], mt.get("rel", "")))
            if os.path.isdir(new) and new not in lst:
                lst[i] = new
                meta[new] = meta.pop(f)
                changed = True
                self.server.event("Clé « %s » retrouvée en %s" % (mt.get("label") or "USB", new[:2]))
        # 3) clé ou disque externe avec un dossier FLIXORA : ajouté tout seul
        known = set(m.get("serial") for m in meta.values())
        for letter, (serial, label, removable) in d.items():
            if serial in known or letter == os.path.splitdrive(os.path.abspath(cfg["folder"]))[0][:1].upper():
                continue
            for name in ("FLIXORA", "Flixora", "flixora", "Films et séries", "Films et series"):
                cand = "%s:\\%s" % (letter, name)
                if os.path.isdir(cand):
                    cand = os.path.normpath(cand)
                    lst.append(cand)
                    meta[cand] = {"serial": serial, "label": label, "rel": name}
                    known.add(serial)
                    changed = True
                    self.server.event("Clé « %s » branchée : son dossier %s est ajouté à FLIXORA" % (label or "USB", cand))
                    break
        if changed:
            cfg["extra_folders"] = lst
            save_config(cfg)
        # 4) on branche / débranche : la bibliothèque est mise à jour tout de suite
        present = tuple(sorted(f for f in lst if os.path.isdir(f)))
        if self.seen is not None and present != self.seen:
            changed = True
        self.seen = present
        return changed

    def loop(self):
        while True:
            try:
                if self.check():
                    self.server.library.scan()
                    self.server.refresh_stats()
            except Exception:
                pass
            time.sleep(5)


class LinkFilms:
    """films ajoutés par un lien : Google Drive (fichier d'origine, donc sa vraie qualité, 1080p…) ou lien direct.
    Rien n'est copié sur le PC : FLIXORA relaie le film, avec l'avance rapide."""

    def __init__(self, server):
        self.server = server

    def list(self):
        return [x for x in (self.server.cfg.get("links") or []) if isinstance(x, dict) and x.get("url")]

    @staticmethod
    def drive_id(url):
        m = re.search(r"drive\.google\.com/(?:file/d/|open\?id=|uc\?(?:.*&)?id=)([\w-]{20,})", url or "") or \
            re.search(r"drive\.usercontent\.google\.com/.*[?&]id=([\w-]{20,})", url or "")
        return m.group(1) if m else None

    @classmethod
    def direct(cls, url):
        """lien de partage → adresse du fichier d'origine (pas l'aperçu basse qualité de Google Drive)"""
        did = cls.drive_id(url)
        if did:
            return "https://drive.usercontent.google.com/download?id=%s&export=download&confirm=t" % did
        return url.strip()

    @staticmethod
    def _open(url, rng=None, timeout=30):
        h = {"User-Agent": "Mozilla/5.0 FLIXORA"}
        if rng:
            h["Range"] = rng
        return urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout)

    @classmethod
    def check(cls, url):
        """vérifie le lien : renvoie (adresse à lire, taille, nom du fichier)"""
        url = (url or "").strip()
        if not url.lower().startswith(("http://", "https://")):
            raise ValueError("Colle un lien qui commence par https://")
        target = cls.direct(url)
        for _ in range(2):
            try:
                r = cls._open(target, "bytes=0-65535")
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 404):
                    raise ValueError("Accès refusé. Sur Google Drive : Partager → « Tous les utilisateurs disposant du lien ».")
                raise ValueError("Le site répond « erreur %d »." % e.code)
            except Exception as e:
                raise ValueError("Lien injoignable : %s" % str(e)[:70])
            ctype = (r.headers.get("Content-Type") or "").lower()
            head = r.read(65536)
            r.close()
            if "text/html" in ctype:
                # Google Drive : page « impossible d'analyser ce fichier » → on suit le bouton « Télécharger quand même »
                page = head.decode("utf-8", "ignore")
                act = re.search(r'action="([^"]+)"', page)
                inputs = dict(re.findall(r'name="([^"]+)" value="([^"]*)"', page))
                if act and inputs.get("id"):
                    target = act.group(1).replace("&amp;", "&") + "?" + urllib.parse.urlencode(inputs)
                    continue
                if cls.drive_id(url):
                    raise ValueError("Google Drive refuse : partage le fichier avec « Tous les utilisateurs disposant du lien », "
                                     "ou attends un peu (Google limite les téléchargements trop nombreux).")
                raise ValueError("Ce lien ouvre une page web, pas un fichier vidéo. Il faut le lien direct du fichier.")
            total = 0
            cr = r.headers.get("Content-Range") or ""
            if "/" in cr and cr.rsplit("/", 1)[1].isdigit():
                total = int(cr.rsplit("/", 1)[1])
            elif r.status == 200:
                total = int(r.headers.get("Content-Length") or 0)
            name = ""
            cd = r.headers.get("Content-Disposition") or ""
            m = re.search(r"filename\*=UTF-8''([^;]+)", cd) or re.search(r'filename="?([^";]+)', cd)
            if m:
                name = urllib.parse.unquote(m.group(1)).strip()
            if not name:
                name = urllib.parse.unquote(urllib.parse.urlsplit(target).path.rsplit("/", 1)[-1])
            if total and total < 1024 * 1024:
                raise ValueError("Ce fichier est trop petit pour être un film.")
            return target, total, name
        raise ValueError("Google Drive n'a pas donné le fichier.")

    def head_names(self):
        out = set()
        for x in self.list():
            if x.get("size"):
                hp, tp = self.server.dav.head_paths(x["direct"], x["size"])
                out.update((os.path.basename(hp), os.path.basename(tp)))
        return out

    def _fetch(self, url, start, length, dest):
        r = self._open(url, "bytes=%d-%d" % (start, start + length - 1), 60)
        try:
            skip = start if r.status == 200 else 0
            tmp, got = dest + ".part", 0
            with open(tmp, "wb") as f:
                while skip > 0:
                    b = r.read(min(1024 * 1024, skip))
                    if not b:
                        break
                    skip -= len(b)
                while got < length:
                    b = r.read(min(1024 * 1024, length - got))
                    if not b:
                        break
                    f.write(b)
                    got += len(b)
            if got == length:
                os.replace(tmp, dest)
            else:
                os.remove(tmp)
        finally:
            r.close()

    def prefetch(self):
        """garde le début (et la fin) de chaque film par lien : démarrage immédiat"""
        dav = self.server.dav
        for x in self.list():
            total = x.get("size") or 0
            if total < 1024 * 1024:
                continue
            hp, tp = dav.head_paths(x["direct"], total)
            try:
                if not dav.head_ready(x["direct"], total):
                    self._fetch(x["direct"], 0, min(dav.HEAD, total), hp)
                if total > dav.HEAD + dav.TAIL and not os.path.isfile(tp):
                    self._fetch(x["direct"], total - dav.TAIL, dav.TAIL, tp)
            except Exception:
                pass

    def loop(self):
        while True:
            try:
                self.prefetch()
            except Exception:
                pass
            time.sleep(300)


class DavSites:
    """sites de stockage en ligne gratuits (WebDAV : Koofr, InfiniCLOUD, pCloud, Yandex…) = bibliothèques en plus.
    Les films restent sur le site ; FLIXORA lit la liste en arrière-plan et relaie la vidéo."""

    def __init__(self, server):
        self.server = server
        self.cache = {}           # étiquette → {"files": [(chemin, taille, date)], "ok", "err", "t"}
        self.lock = threading.Lock()

    def list(self):
        return [d for d in (self.server.cfg.get("dav") or []) if isinstance(d, dict) and d.get("url")]

    @staticmethod
    def tag(d):
        return "@" + hashlib.sha1((d["url"].rstrip("/") + "|" + d.get("user", "")).lower().encode()).hexdigest()[:6]

    @staticmethod
    def _auth(user, pwd):
        import base64
        return "Basic " + base64.b64encode(("%s:%s" % (user, pwd)).encode("utf-8")).decode()

    @classmethod
    def propfind(cls, url, user, pwd, timeout=25):
        import xml.etree.ElementTree as ET
        body = (b'<?xml version="1.0" encoding="utf-8"?><d:propfind xmlns:d="DAV:"><d:prop>'
                b'<d:resourcetype/><d:getcontentlength/><d:getlastmodified/></d:prop></d:propfind>')
        req = urllib.request.Request(url, data=body, method="PROPFIND",
                                     headers={"Depth": "1", "Content-Type": "application/xml; charset=utf-8",
                                              "Authorization": cls._auth(user, pwd), "User-Agent": "FLIXORA"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            root = ET.fromstring(r.read())
        out = []
        for resp in root.iter("{DAV:}response"):
            href = resp.findtext("{DAV:}href") or ""
            is_dir = resp.find(".//{DAV:}collection") is not None
            size = resp.findtext(".//{DAV:}getcontentlength") or "0"
            mod = resp.findtext(".//{DAV:}getlastmodified") or ""
            try:
                import email.utils
                t = int(email.utils.parsedate_to_datetime(mod).timestamp()) if mod else 0
            except Exception:
                t = 0
            out.append((urllib.parse.unquote(urllib.parse.urlsplit(href).path), is_dir, int(size or 0), t))
        return out

    @classmethod
    def walk(cls, d, max_dirs=400):
        """tous les fichiers vidéo du site : [(chemin relatif, taille, date)]"""
        base = d["url"].rstrip("/") + "/"
        base_path = urllib.parse.unquote(urllib.parse.urlsplit(base).path)
        todo, seen, files = [base_path], set(), []
        while todo and len(seen) < max_dirs:
            cur = todo.pop(0)
            if cur in seen:
                continue
            seen.add(cur)
            url = urllib.parse.urlunsplit(urllib.parse.urlsplit(base)[:2] + (urllib.parse.quote(cur), "", ""))
            for path, is_dir, size, t in cls.propfind(url, d.get("user", ""), d.get("pwd", "")):
                if path.rstrip("/") == cur.rstrip("/") or not path.startswith(base_path):
                    continue
                rel = path[len(base_path):].strip("/")
                name = rel.rsplit("/", 1)[-1]
                if not rel or name.startswith("."):
                    continue
                if is_dir:
                    if rel.count("/") < 5:
                        todo.append(path if path.endswith("/") else path + "/")
                elif is_video(name) or is_audio(name) or os.path.splitext(name)[1].lower() in (".jpg", ".jpeg", ".png", ".webp"):
                    files.append((rel, size, t))
        return files

    def file_url(self, d, rel, with_login=True):
        sp = urllib.parse.urlsplit(d["url"].rstrip("/") + "/")
        netloc = sp.netloc
        if with_login and d.get("user"):
            netloc = "%s:%s@%s" % (urllib.parse.quote(d["user"], safe=""), urllib.parse.quote(d.get("pwd", ""), safe=""), netloc)
        base_path = urllib.parse.quote(urllib.parse.unquote(sp.path))      # « Mes films » → « Mes%20films »
        return urllib.parse.urlunsplit((sp.scheme, netloc, base_path + urllib.parse.quote(rel), "", ""))

    def _req(self, d, rel, method, data=None, headers=None, timeout=60):
        url = self.file_url(d, rel, False)
        h = {"Authorization": self._auth(d.get("user", ""), d.get("pwd", "")), "User-Agent": "FLIXORA"}
        h.update(headers or {})
        return urllib.request.urlopen(urllib.request.Request(url, data=data, method=method, headers=h), timeout=timeout)

    def mkdirs(self, d, rel_dir):
        cur = ""
        for part in [x for x in rel_dir.split("/") if x]:
            cur += part + "/"
            try:
                self._req(d, cur, "MKCOL", timeout=30).close()
            except urllib.error.HTTPError as e:
                if e.code not in (405, 409, 301, 302):     # 405 = existe déjà
                    raise

    def put(self, d, local, rel, on_progress=None, stop=None):
        """envoie un fichier sur le site (par morceaux, avec la progression)"""
        size = os.path.getsize(local)
        if "/" in rel:
            self.mkdirs(d, rel.rsplit("/", 1)[0])

        class Body:
            def __init__(self, f):
                self.f, self.done = f, 0

            def read(self, n=-1):
                if stop and stop():
                    raise IOError("envoi arrêté")
                b = self.f.read(1024 * 1024 if n is None or n < 0 else min(n, 1024 * 1024))
                self.done += len(b)
                if on_progress and size:
                    on_progress(self.done / size)
                return b

            def __len__(self):
                return size
        with open(local, "rb") as f:
            try:
                self._req(d, rel, "PUT", data=Body(f), timeout=600,
                          headers={"Content-Length": str(size), "Content-Type": "video/mp4"}).close()
            except urllib.error.HTTPError as e:
                if e.code == 507:
                    raise RuntimeError("plus de place sur le site")
                if e.code == 413:
                    raise RuntimeError("fichier trop gros pour ce site")
                raise RuntimeError("le site a refusé l'envoi (erreur %d)" % e.code)

    @staticmethod
    def preset_of(d):
        for p in DAV_PRESETS:
            if p["id"] == d.get("preset"):
                return p
        return DAV_PRESETS[-1]

    def send_film(self, d, src, on_state, stop=None):
        """met un film du PC sur le site, en 1080p maximum. L'original reste sur ton PC."""
        name = os.path.basename(src)
        stem = os.path.splitext(name)[0]
        mx = self.preset_of(d).get("max") or 0
        inf = video_info(src)
        try:
            with open(src, "rb") as fh:
                well_made = self.mp4_layout(fh.read(512 * 1024)) == "ok"
        except OSError:
            well_made = False
        ok_as_is = (well_made and inf.get("h", 0) <= 1088 and inf.get("vc") in ("h264",) and name.lower().endswith(".mp4")
                    and inf.get("ac", "aac") in ("aac", "mp3", "") and (not mx or os.path.getsize(src) < mx))
        m = SXE.search(stem)
        if m:
            show = tidy(JUNK.sub("", stem[: m.start()].replace("_", " ").replace(".", " "))) or "Série"
            rel = "Séries/%s/%s.mp4" % (show, stem)
        else:
            rel = "Films/%s.mp4" % stem
        work = None
        try:
            if ok_as_is:
                up = src
            else:
                work = os.path.join(self.server.library.cache_dir, "envoi_" + hashlib.sha1(src.encode("utf-8")).hexdigest()[:10] + ".mp4")
                on_state("Conversion en 1080p", 0)
                make_1080p(src, work, mx, lambda f: on_state("Conversion en 1080p", f), stop)
                up = work
                if mx and os.path.getsize(up) >= mx:
                    raise RuntimeError("même réduit, le fichier dépasse la limite de %s par fichier" % self.preset_of(d)["name"])
            on_state("Envoi sur %s" % (d.get("name") or "le site"), 0)
            self.put(d, up, rel, lambda f: on_state("Envoi sur %s" % (d.get("name") or "le site"), f), stop)
        finally:
            if work:
                try:
                    os.remove(work)      # seulement la copie temporaire, jamais ton film
                except OSError:
                    pass
        return rel

    def refresh(self):
        changed = False
        for d in self.list():
            tg = self.tag(d)
            try:
                files = sorted(self.walk(d))
                with self.lock:
                    old = self.cache.get(tg, {})
                    if old.get("files") != files:
                        changed = True
                    self.cache[tg] = {"files": files, "ok": True, "err": "", "t": time.time()}
            except Exception as e:
                with self.lock:
                    old = self.cache.get(tg, {})
                    # site injoignable : on garde la dernière liste (les films ne disparaissent pas)
                    self.cache[tg] = dict(old, ok=False, err=str(e)[:90])
        valid = set(self.tag(d) for d in self.list())
        with self.lock:
            for k in [k for k in self.cache if k not in valid]:
                self.cache.pop(k)
                changed = True
        if changed:
            threading.Thread(target=lambda: (self.server.library.scan(), self.server.refresh_stats()), daemon=True).start()
        self._check_layouts()
        self.prefetch()
        return changed

    # ------------------------------------------------------------------ vidéos « mal rangées »
    # MP4 en morceaux (fragmenté) ou index à la fin : le téléphone ne connaît pas la durée et ne peut pas avancer.
    # FLIXORA réorganise le fichier sans le réencoder (image et son identiques) et le remet à sa place.

    # ------------------------------------------------------------------ démarrage immédiat
    # le PC garde le début (et la fin) de chaque film du site : la lecture démarre tout de suite,
    # la suite arrive du site pendant que tu regardes le début
    HEAD = 32 * 1024 * 1024
    TAIL = 4 * 1024 * 1024
    MAX_CACHE = 6 * 1024 ** 3

    def _cache_dir(self):
        d = os.path.join(self.server.library.cache_dir, "debuts_films")
        os.makedirs(d, exist_ok=True)
        return d

    def head_paths(self, url, total, mt=0):
        # adresse + taille + date : un film réparé (même taille, contenu réorganisé) n'utilise jamais l'ancien début
        k = hashlib.sha1(("%s|%d|%d|v2" % (urllib.parse.urlsplit(url)._replace(netloc=urllib.parse.urlsplit(url).hostname or "").geturl(),
                                           total, int(mt or 0))).encode("utf-8")).hexdigest()[:16]
        d = self._cache_dir()
        return os.path.join(d, k + ".debut"), os.path.join(d, k + ".fin")

    def head_ready(self, url, total, mt=0):
        hp, _tp = self.head_paths(url, total, mt)
        try:
            return os.path.getsize(hp) == min(self.HEAD, total)
        except OSError:
            return False

    def _fetch_range(self, d, rel, start, length, dest):
        r = self._req(d, rel, "GET", headers={"Range": "bytes=%d-%d" % (start, start + length - 1)}, timeout=60)
        try:
            skip = start if r.status == 200 else 0        # le site a ignoré la demande de partie
            tmp = dest + ".part"
            got = 0
            with open(tmp, "wb") as f:
                while skip > 0:
                    b = r.read(min(1024 * 1024, skip))
                    if not b:
                        break
                    skip -= len(b)
                while got < length:
                    b = r.read(min(1024 * 1024, length - got))
                    if not b:
                        break
                    f.write(b)
                    got += len(b)
            if got == length:
                os.replace(tmp, dest)
            else:
                os.remove(tmp)
        finally:
            r.close()

    def _head_same(self, d, rel, hp):
        """le début gardé correspond-il toujours au fichier du site ? (4 Ko au début et au milieu)"""
        try:
            with open(hp, "rb") as f:
                a0 = f.read(4096)
                f.seek(max(0, os.path.getsize(hp) // 2))
                mid = f.tell()
                a1 = f.read(4096)
            for off, exp in ((0, a0), (mid, a1)):
                r = self._req(d, rel, "GET", headers={"Range": "bytes=%d-%d" % (off, off + len(exp) - 1)}, timeout=30)
                try:
                    if r.status != 206:
                        return True          # le site ne sait pas envoyer une partie : on ne peut pas vérifier
                    if r.read(len(exp)) != exp:
                        return False
                finally:
                    r.close()
            return True
        except Exception:
            return True

    def _prefetch_worker(self):
        try:
            todo = []
            for d, tg, files in self.sources():
                for rel, size, t in files:
                    if size < 1024 * 1024 or not is_video(rel.rsplit("/", 1)[-1]):
                        continue
                    todo.append((t, d, rel, size))
            todo.sort(key=lambda x: -x[0])                 # les plus récents d'abord
            keep = set()
            for t, d, rel, size in todo:
                url = self.file_url(d, rel)
                hp, tp = self.head_paths(url, size, t)
                keep.update((os.path.basename(hp), os.path.basename(tp)))
                try:
                    if self.head_ready(url, size, t) and not self._head_same(d, rel, hp):
                        for fp_ in (hp, tp):
                            if os.path.isfile(fp_):
                                os.remove(fp_)
                        self.server.event("Début gardé de « %s » mis à jour (le fichier a changé sur le site)" % rel.rsplit("/", 1)[-1])
                    if not self.head_ready(url, size, t):
                        self._fetch_range(d, rel, 0, min(self.HEAD, size), hp)
                    if size > self.HEAD + self.TAIL and not os.path.isfile(tp):
                        self._fetch_range(d, rel, size - self.TAIL, self.TAIL, tp)
                except Exception:
                    pass
            # ménage : débuts de films qui ne sont plus sur le site, et place maximale
            keep.update(self.server.links.head_names())
            files = []
            for n in os.listdir(self._cache_dir()):
                fp = os.path.join(self._cache_dir(), n)
                if n not in keep and not n.endswith(".part"):
                    try:
                        os.remove(fp)
                    except OSError:
                        pass
                elif os.path.isfile(fp):
                    files.append((os.path.getmtime(fp), os.path.getsize(fp), fp))
            used = sum(f[1] for f in files)
            for mt, sz, fp in sorted(files):
                if used <= self.MAX_CACHE:
                    break
                try:
                    os.remove(fp)
                    used -= sz
                except OSError:
                    pass
        finally:
            self._prefetching = False

    def prefetch(self):
        if getattr(self, "_prefetching", False):
            return
        self._prefetching = True
        threading.Thread(target=self._prefetch_worker, daemon=True).start()

    def _fix_db_path(self):
        return os.path.join(self.server.library.cache_dir, "rangement_sites.json")

    def _fix_db(self):
        try:
            with open(self._fix_db_path(), "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _fix_save(self, db):
        try:
            tmp = self._fix_db_path() + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(db, f)
            os.replace(tmp, self._fix_db_path())
        except Exception:
            pass

    @staticmethod
    def mp4_layout(head):
        """lit les boîtes du début d'un MP4 : ok, fragmente, index_fin ou inconnu"""
        import struct
        pos, seen_mdat = 0, False
        while pos + 8 <= len(head):
            size, kind = struct.unpack(">I4s", head[pos:pos + 8])
            hdr = 8
            if size == 1 and pos + 16 <= len(head):
                size = struct.unpack(">Q", head[pos + 8:pos + 16])[0]
                hdr = 16
            kind = kind.decode("latin-1")
            if kind == "moov":
                body = head[pos + hdr: pos + size]
                if b"mvex" in body[:min(len(body), 4 * 1024 * 1024)]:
                    return "fragmente"
                return "index_fin" if seen_mdat else "ok"
            if kind == "moof":
                return "fragmente"
            if kind == "mdat":
                return "index_fin"       # les images avant l'index : il est à la fin
            if size < 8:
                return "inconnu"
            pos += size
        return "inconnu"

    def _head(self, d, rel, n=512 * 1024):
        r = self._req(d, rel, "GET", headers={"Range": "bytes=0-%d" % (n - 1)}, timeout=40)
        try:
            return r.read(n)
        finally:
            r.close()

    def _check_layouts(self):
        if getattr(self, "_fixing", False):
            return
        self._fixing = True
        threading.Thread(target=self._fix_worker, daemon=True).start()

    def _fix_worker(self):
        try:
            db = self._fix_db()
            for d, tg, files in self.sources():
                for rel, size, t in files:
                    if not rel.lower().endswith((".mp4", ".m4v", ".mov")) or size < 1024 * 1024:
                        continue
                    key = "%s|%s|%d" % (tg, rel, size)
                    if db.get(key) in ("ok", "repare", "echec2"):
                        continue
                    try:
                        lay = self.mp4_layout(self._head(d, rel))
                    except Exception:
                        continue
                    if lay in ("ok", "inconnu"):
                        db[key] = "ok"
                        self._fix_save(db)
                        continue
                    name = rel.rsplit("/", 1)[-1]
                    why = "en morceaux" if lay == "fragmente" else "avec son index à la fin"
                    self.server.event("☁ « %s » est %s : on ne peut pas y avancer. FLIXORA la réorganise "
                                      "(même image, même son, rien n'est réencodé)…" % (name, why))
                    try:
                        new_size = self._repair(d, rel, size)
                        db[key] = "repare"
                        db["%s|%s|%d" % (tg, rel, new_size)] = "ok"
                        self.server.event("✓ « %s » réparée sur %s : l'avance rapide marche." % (name, d.get("name") or "le site"))
                    except Exception as e:
                        db[key] = "echec2" if db.get(key) == "echec" else "echec"
                        self.server.event("☁ « %s » : réparation impossible (%s). Le fichier sur le site n'a pas été touché."
                                          % (name, str(e)[:90]))
                    self._fix_save(db)
            # la liste a changé (nouvelle taille) : on la relit
        finally:
            self._fixing = False

    def _repair(self, d, rel, size):
        ff = find_tool("ffmpeg")
        if not ff:
            raise RuntimeError("ffmpeg manque")
        cache = self.server.library.cache_dir
        free = shutil.disk_usage(cache).free
        if free < size * 2.2:
            raise RuntimeError("pas assez de place libre sur ton PC pour la réparer (%.1f Go nécessaires)" % (size * 2.2 / 1e9))
        h = hashlib.sha1(rel.encode("utf-8")).hexdigest()[:10]
        src, out = os.path.join(cache, "rep_%s_in.mp4" % h), os.path.join(cache, "rep_%s_out.mp4" % h)
        try:
            r = self._req(d, rel, "GET", timeout=120)          # 1) téléchargement
            got = 0
            with open(src, "wb") as f:
                while True:
                    b = r.read(1024 * 1024)
                    if not b:
                        break
                    f.write(b)
                    got += len(b)
            r.close()
            if got != size:
                raise RuntimeError("téléchargement incomplet")
            before = video_info(src).get("dur") or 0
            # 2) réorganisation sans réencodage
            res = subprocess.run([ff, "-y", "-loglevel", "error", "-i", src, "-map", "0:v", "-map", "0:a?", "-map", "0:s?",
                                  "-c", "copy", "-c:s", "mov_text", "-movflags", "+faststart", out],
                                 capture_output=True, text=True, creationflags=NO_WINDOW)
            if res.returncode != 0 or not os.path.isfile(out):
                res = subprocess.run([ff, "-y", "-loglevel", "error", "-i", src, "-map", "0:v", "-map", "0:a?",
                                      "-c", "copy", "-movflags", "+faststart", out],
                                     capture_output=True, text=True, creationflags=NO_WINDOW)
            if res.returncode != 0 or not os.path.isfile(out):
                raise RuntimeError("réorganisation impossible")
            after = video_info(out).get("dur") or 0
            if not after or (before and abs(after - before) > max(5, before * 0.01)):
                raise RuntimeError("la copie ne fait pas la même durée")
            with open(out, "rb") as f:
                if self.mp4_layout(f.read(512 * 1024)) != "ok":
                    raise RuntimeError("la copie n'est pas mieux rangée")
            # 3) envoi sous un nom provisoire caché, vérification, puis remplacement
            folder = rel.rsplit("/", 1)[0] + "/" if "/" in rel else ""
            tmp_rel = folder + ".flixora_" + rel.rsplit("/", 1)[-1]
            self.put(d, out, tmp_rel)
            new_size = os.path.getsize(out)
            listing = self.propfind(self.file_url(d, folder, False) if folder else d["url"].rstrip("/") + "/",
                                    d.get("user", ""), d.get("pwd", ""))
            if not any(p.rstrip("/").endswith("/" + tmp_rel.rsplit("/", 1)[-1]) and sz == new_size for p, _dir, sz, _t in listing):
                raise RuntimeError("envoi de la copie pas vérifié")
            dest = self.file_url(d, rel, False)
            self._req(d, tmp_rel, "MOVE", headers={"Destination": dest, "Overwrite": "T"}, timeout=120).close()
            # le début gardé sur le PC correspond à l'ancien fichier : on l'oublie
            try:
                for t_ in list(set([0] + [f[2] for dd, tg, fl in self.sources() for f in fl if f[0] == rel])):
                    for sz in (size, new_size):
                        for fp_ in self.head_paths(self.file_url(d, rel), sz, t_):
                            if os.path.isfile(fp_):
                                os.remove(fp_)
            except Exception:
                pass
            return new_size
        finally:
            for x in (src, out):
                try:
                    os.remove(x)        # seulement les copies de travail sur ton PC
                except OSError:
                    pass

    def loop(self):
        while True:
            try:
                if self.list():
                    self.refresh()
            except Exception:
                pass
            time.sleep(180)

    def sources(self):
        with self.lock:
            return [(d, self.tag(d), list(self.cache.get(self.tag(d), {}).get("files", []))) for d in self.list()]

    def status(self):
        out = []
        for d in self.list():
            c = self.cache.get(self.tag(d), {})
            out.append({"name": d.get("name") or urllib.parse.urlsplit(d["url"]).netloc, "url": d["url"],
                        "user": d.get("user", ""), "ok": c.get("ok", False), "wait": not c,
                        "n": sum(1 for f in c.get("files", []) if is_video(f[0].rsplit("/", 1)[-1])),
                        "err": c.get("err", "")})
        return out

    @classmethod
    def test(cls, url, user, pwd):
        url = (url or "").strip()
        if not url.lower().startswith(("https://", "http://")):
            raise ValueError("L'adresse doit commencer par https:// (c'est l'adresse WebDAV donnée par le site).")
        try:
            cls.propfind(url.rstrip("/") + "/", user, pwd, timeout=15)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise ValueError("Identifiant ou mot de passe refusé. Certains sites demandent un mot de passe "
                                 "d'application spécial pour WebDAV (Koofr, Yandex) : crée-le dans leurs réglages.")
            raise ValueError("Le site répond « erreur %d » : vérifie l'adresse WebDAV." % e.code)
        except Exception as e:
            raise ValueError("Impossible de joindre le site : %s" % str(e)[:80])


class Peers:
    """autres FLIXORA Server : leurs films s'ajoutent à cette bibliothèque (ils restent sur leur PC)"""
    SEP = "~"

    def __init__(self, server):
        self.server = server
        self.cache = {}          # préfixe → {"items": [...], "ok": bool, "t": …, "err": ""}
        self.lock = threading.Lock()

    def list(self):
        return [p for p in (self.server.cfg.get("peers") or []) if isinstance(p, dict) and p.get("url") and p.get("key")]

    @staticmethod
    def prefix(p):
        return "s" + hashlib.sha1(p["key"].encode()).hexdigest()[:6]

    def find(self, any_id):
        """« s1a2b3~f12 » → (serveur, « f12 »)"""
        if self.SEP not in any_id or not any_id.startswith("s"):
            return None, None
        pfx, orig = any_id.split(self.SEP, 1)
        for p in self.list():
            if self.prefix(p) == pfx:
                return p, orig
        return None, None

    def fetch(self, p, timeout=20):
        req = urllib.request.Request(p["url"].rstrip("/") + "/api/catalog?fast=1&nopeers=1",
                                     headers={"X-Code": p["key"], "User-Agent": "FLIXORA"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def refresh(self):
        changed = False
        for p in self.list():
            pfx = self.prefix(p)
            try:
                try:
                    cat = self.fetch(p)
                except Exception:
                    cat = None
                    for h in p.get("hosts") or []:          # l'adresse a changé : on essaie les autres
                        url = h.rstrip("/") if h.startswith("http") else "http://" + h
                        if url == p["url"]:
                            continue
                        try:
                            cat = self.fetch(dict(p, url=url), timeout=10)
                            p["url"] = url
                            save_config(self.server.cfg)
                            break
                        except Exception:
                            pass
                    if cat is None:
                        raise
                items = []
                for it in cat.get("items") or []:
                    it = json.loads(json.dumps(it))
                    it["id"] = pfx + self.SEP + it["id"]
                    it["server"] = p.get("name") or cat.get("name") or "Autre serveur"
                    for se in it.get("seasons") or []:
                        for e in se.get("episodes") or []:
                            e["id"] = pfx + self.SEP + e["id"]
                    items.append(it)
                with self.lock:
                    old = self.cache.get(pfx, {})
                    if not old.get("ok") or len(old.get("items", [])) != len(items) or \
                            json.dumps(old.get("items"), sort_keys=True) != json.dumps(items, sort_keys=True):
                        changed = True
                    self.cache[pfx] = {"items": items, "ok": True, "t": time.time(), "err": "", "name": cat.get("name", "")}
            except Exception as e:
                with self.lock:
                    old = self.cache.get(pfx, {})
                    # serveur éteint : on garde ses films affichés 10 min, puis on les cache (ils reviendront)
                    keep = old.get("items", []) if time.time() - old.get("t", 0) < 600 else []
                    if old.get("ok") or (old.get("items") and not keep):
                        changed = True
                    self.cache[pfx] = dict(old, ok=False, err=str(e)[:80], items=keep)
        valid = set(self.prefix(p) for p in self.list())
        with self.lock:
            for k in [k for k in self.cache if k not in valid]:
                self.cache.pop(k, None)
                changed = True
        if changed:
            self.server.library.merge_peers()
            self.server.refresh_stats()
        return changed

    def loop(self):
        while True:
            try:
                if self.list():
                    self.refresh()
            except Exception:
                pass
            time.sleep(90)

    def items(self):
        with self.lock:
            out = []
            for v in self.cache.values():
                out += v.get("items", [])
            return out

    def status(self):
        out = []
        for p in self.list():
            c = self.cache.get(self.prefix(p), {})
            out.append({"name": p.get("name") or c.get("name") or "Autre serveur", "url": p["url"],
                        "ok": c.get("ok", False), "n": len(c.get("items", [])), "err": c.get("err", ""),
                        "pfx": self.prefix(p)})
        return out

    @staticmethod
    def from_invite(code):
        """code « FLIXORA-… » créé sur l'autre FLIXORA Server → (adresse qui répond, clé, nom)"""
        import base64
        m = re.search(r"FLIXORA-([A-Za-z0-9_\-]+)", code or "")
        if not m:
            raise ValueError("Ce n'est pas un code d'invitation FLIXORA (il commence par FLIXORA-).")
        b = m.group(1)
        data = json.loads(base64.urlsafe_b64decode(b + "=" * (-len(b) % 4)).decode("utf-8"))
        key, hosts = data.get("c", ""), data.get("h") or []
        mine = set(all_hosts())
        tried = []
        for h in hosts:
            if h in mine:
                raise ValueError("C'est une invitation de CE PC : crée-la sur l'autre PC.")
            url = h.rstrip("/") if h.startswith("http") else "http://" + h
            try:
                req = urllib.request.Request(url + "/api/ping", headers={"X-Code": key})
                with urllib.request.urlopen(req, timeout=6) as r:
                    o = json.loads(r.read().decode("utf-8"))
                if o.get("ok"):
                    return {"url": url, "key": key, "hosts": hosts,
                            "name": data.get("n") or o.get("name") or "Autre serveur"}
                tried.append(h + " (code refusé)")
            except Exception:
                tried.append(h)
        raise ValueError("L'autre serveur ne répond pas. Il doit être allumé avec FLIXORA Server ouvert "
                         "(même Wi-Fi, Tailscale ou accès par Internet).")


class Shield:
    """protection anti-DDoS de la porte Internet : chaque adresse a une réserve de demandes qui se remplit
    toute seule (assez pour charger toutes les affiches d'un coup), un nombre limité de connexions en même temps,
    et celles qui insistent trop sont bloquées 15 minutes. Cloudflare arrête déjà les grosses attaques avant ton PC."""
    CAP, RATE = 240.0, 40.0          # 240 demandes d'un coup, puis 40 par seconde
    MAX_CONN = 48                    # connexions en même temps pour une seule adresse
    MAX_ALL = 400                    # connexions en même temps pour tout Internet
    BAN = 900                        # 15 minutes
    MAX_BODY = 8 * 1024 * 1024       # envoi maximum (8 Mo)

    def __init__(self):
        self.lock = threading.Lock()
        self.tok = {}                # ip -> [jetons, dernière fois]
        self.act = {}                # ip -> connexions en cours
        self.strk = {}               # ip -> [refus, depuis]
        self.ban = {}                # ip -> jusqu'à quand
        self.all = 0
        self.blocked = 0
        self.on_ban = None

    def check(self, ip):
        """None = ok, sinon le code à renvoyer"""
        now = time.time()
        with self.lock:
            until = self.ban.get(ip)
            if until:
                if until > now:
                    self.blocked += 1
                    return 403
                self.ban.pop(ip, None)
            if self.all >= self.MAX_ALL or self.act.get(ip, 0) >= self.MAX_CONN:
                return self._strike(ip, now)
            t = self.tok.get(ip)
            if not t:
                t = self.tok[ip] = [self.CAP, now]
            t[0] = min(self.CAP, t[0] + (now - t[1]) * self.RATE)
            t[1] = now
            if t[0] < 1:
                return self._strike(ip, now)
            t[0] -= 1
            if len(self.tok) > 20000:                       # ménage : on oublie les adresses calmes
                for k in [k for k, v in self.tok.items() if now - v[1] > 120][:10000]:
                    self.tok.pop(k, None)
            return None

    def _strike(self, ip, now):
        self.blocked += 1
        s_ = self.strk.get(ip)
        if not s_ or now - s_[1] > 60:
            s_ = self.strk[ip] = [0, now]
        s_[0] += 1
        if s_[0] >= 30:                                     # 30 refus en une minute : bloquée 15 min
            self.ban[ip] = now + self.BAN
            self.strk.pop(ip, None)
            if self.on_ban:
                try:
                    self.on_ban(ip)
                except Exception:
                    pass
            return 403
        return 429

    def enter(self, ip):
        with self.lock:
            self.act[ip] = self.act.get(ip, 0) + 1
            self.all += 1

    def leave(self, ip):
        with self.lock:
            n = self.act.get(ip, 1) - 1
            if n > 0:
                self.act[ip] = n
            else:
                self.act.pop(ip, None)
            self.all = max(0, self.all - 1)

    def stats(self):
        now = time.time()
        with self.lock:
            return {"bans": sum(1 for v in self.ban.values() if v > now), "blocked": self.blocked, "active": self.all}


SHIELD = Shield()
# logiciels qui « aspirent » un site entier ou téléchargent en masse : refusés sur la porte Internet
SCRAPER_UA = re.compile(r"httrack|wget|python-requests|scrapy|go-http-client|libwww|webcopier|webzip|"
                        r"offline ?explorer|sitesucker|teleport ?pro|webripper|website ?extractor|wfetch|larbin|"
                        r"aria2|internet download manager|\bidm\b|flashget|getright|jdownloader|yt-dlp|youtube-dl|curl/", re.I)


class PublicHandler(Handler):
    """porte Internet (Tailscale Funnel / Cloudflare) : mêmes films, règles strictes + protection anti-DDoS"""
    public = True
    timeout = 120                    # connexion muette ou volontairement lente : libérée plus vite

    def _ip(self):
        ip = (self.headers.get("CF-Connecting-IP") or "").strip()     # Cloudflare donne la vraie adresse
        if ip:
            return ip
        return Handler._ip(self)

    def parse_request(self):
        self._sh = None
        if not BaseHTTPRequestHandler.parse_request(self):
            return False
        ip = self._ip()
        code = SHIELD.check(ip)
        if not code and SCRAPER_UA.search(self.headers.get("User-Agent") or ""):
            code = 403
        if not code and self.command in ("POST", "PUT"):
            try:
                if int(self.headers.get("Content-Length") or 0) > SHIELD.MAX_BODY:
                    code = 413
            except ValueError:
                code = 400
        if code:
            self.close_connection = True
            try:
                body = b"Trop de demandes. Reessaie dans un moment." if code == 429 else b"Acces bloque."
                self.send_response(code)
                if code == 429:
                    self.send_header("Retry-After", "5")
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                self.wfile.write(body)
            except Exception:
                pass
            return False
        self._sh = ip
        SHIELD.enter(ip)
        return True

    def handle_one_request(self):
        self._sh = None
        try:
            BaseHTTPRequestHandler.handle_one_request(self)
        finally:
            if self._sh:
                SHIELD.leave(self._sh)
                self._sh = None


def pip_module(module, package, on_log=None):
    """importe un module ; s'il manque, l'installe une fois (pip --user, sans fenêtre)"""
    import importlib
    try:
        return importlib.import_module(module)
    except Exception:
        pass
    if on_log:
        on_log("Installation de « %s » (une seule fois)…" % package)
    exe = sys.executable or "python"
    if exe.lower().endswith("pythonw.exe") and os.path.isfile(exe[:-len("pythonw.exe")] + "python.exe"):
        exe = exe[:-len("pythonw.exe")] + "python.exe"
    subprocess.run([exe, "-m", "pip", "install", "--user", "-U", "--quiet", package], capture_output=True, timeout=900,
                   creationflags=0x08000000 if os.name == "nt" else 0)
    import site
    try:
        site.addsitedir(site.getusersitepackages())
    except Exception:
        pass
    importlib.invalidate_caches()
    return importlib.import_module(module)


class DiscordBot:
    """Bot Discord FLIXORA : un panneau dans ton salon (demander l'accès, nouveautés, chercher un titre),
    les annonces des nouveaux films et séries, et toi seul qui acceptes ou refuses les demandes en message privé."""
    RED = 0xFFFFFF

    def __init__(self, server):
        self.server = server
        self.client = None
        self.loop = None
        self.thread = None
        self.state = "Arrêté"
        self.name = ""

    # ---- réglages
    @property
    def cfg(self):
        return self.server.cfg

    def token(self):
        return (self.cfg.get("discord_bot") or {}).get("token", "")

    def channel_id(self):
        try:
            return int((self.cfg.get("discord_bot") or {}).get("salon") or 0)
        except ValueError:
            return 0

    def fix_salon(self):
        """le salon choisi n'existe plus (renommé ou supprimé par /installer) : on prend 📢・annonces tout seul"""
        if time.time() - getattr(self, "_fix_at", 0) < 300:
            return 0
        self._fix_at = time.time()
        try:
            for g in self.rest("GET", "/users/@me/guilds") or []:
                chans = self.rest("GET", "/guilds/%s/channels" % g["id"]) or []
                if not any(c.get("name") == "flixora-donnees" for c in chans):
                    continue
                best = [c for c in chans if c.get("type") in (0, 5) and c.get("name") == "📢・annonces"] or \
                       [c for c in chans if c.get("type") in (0, 5) and "annonce" in c.get("name", "")]
                if best:
                    self.cfg.setdefault("discord_bot", {})["salon"] = str(best[0]["id"])
                    self.cfg["discord_bot"].pop("watch_msg", None)
                    save_config(self.cfg)
                    self.log("le salon a changé : j'utilise maintenant #%s" % best[0]["name"])
                    return int(best[0]["id"])
        except Exception as e:
            self.log("salon : %s" % e)
        return 0

    def app_id(self):
        import base64
        t = self.token().split(".")[0]
        try:
            return base64.b64decode(t + "=" * (-len(t) % 4)).decode()
        except Exception:
            return ""

    def secret(self):
        """secret partagé avec le bot sur Vercel (FLIXORA_SECRET) : il signe les clés « dc:… »"""
        b = self.cfg.setdefault("discord_bot", {})
        if not b.get("secret"):
            b["secret"] = secrets.token_urlsafe(24)
            save_config(self.cfg)
        return b["secret"]

    def cloud(self):
        return bool((self.cfg.get("discord_bot") or {}).get("cloud"))

    def rest(self, method, path, body=None, files=None, timeout=10):
        """appel direct à l'API Discord avec le jeton du bot (sans connexion permanente)"""
        url = "https://discord.com/api/v10" + path
        hdr = {"Authorization": "Bot " + self.token(), "User-Agent": "FLIXORA (math_0235)"}
        data = None
        if files:
            bd = "flx" + secrets.token_hex(8)
            parts = []
            parts.append(("--%s\r\nContent-Disposition: form-data; name=\"payload_json\"\r\nContent-Type: application/json\r\n\r\n%s\r\n"
                          % (bd, json.dumps(body or {}))).encode("utf-8"))
            for n_, (fname, blob, ctype) in enumerate(files):
                parts.append(("--%s\r\nContent-Disposition: form-data; name=\"files[%d]\"; filename=\"%s\"\r\nContent-Type: %s\r\n\r\n"
                              % (bd, n_, fname, ctype)).encode("utf-8") + blob + b"\r\n")
            parts.append(("--%s--\r\n" % bd).encode())
            data = b"".join(parts)
            hdr["Content-Type"] = "multipart/form-data; boundary=" + bd
        elif body is not None:
            data = json.dumps(body).encode("utf-8")
            hdr["Content-Type"] = "application/json"
        r = urllib.request.Request(url, data=data, method=method, headers=hdr)
        with urllib.request.urlopen(r, timeout=timeout) as resp:
            txt = resp.read()
        return json.loads(txt) if txt else None

    _gi = {"at": 0}

    def guild(self):
        """ton serveur Discord, le rôle FLIXORA et les salons du bot (gardés 10 min)"""
        g = self._gi
        if g.get("guild") and time.time() - g["at"] < 600:
            return g
        gs = self.rest("GET", "/users/@me/guilds") or []
        if not gs:
            raise RuntimeError("le bot n'est sur aucun serveur")
        gid, chans = gs[0]["id"], None
        for gg in gs:                          # le serveur qui a le salon #flixora-donnees (comme le bot)
            try:
                cs = self.rest("GET", "/guilds/%s/channels" % gg["id"]) or []
            except Exception:
                continue
            if any(c.get("name") == "flixora-donnees" for c in cs):
                gid, chans = gg["id"], cs
                break
        roles = self.rest("GET", "/guilds/%s/roles" % gid) or []
        if chans is None:
            chans = self.rest("GET", "/guilds/%s/channels" % gid) or []
        g.update({"guild": gid, "role": next((r["id"] for r in roles if r.get("name") == "FLIXORA" and not r.get("managed")), ""),
                  "friends": next((r["id"] for r in roles if r.get("name") == "Amis FLIXORA" and not r.get("managed")), ""),
                  "data": next((c["id"] for c in chans if c.get("name") == "flixora-donnees"), ""), "at": time.time()})
        return g

    _acc_cache = {}

    def discord_ok(self, code):
        """« dc:<id>:<signature> » : bonne signature ET la personne a encore le rôle FLIXORA (vérifié toutes les 10 min)"""
        try:
            _, uid, sig = code.split(":", 2)
        except ValueError:
            return False
        good = hmac.new(self.secret().encode(), uid.encode(), hashlib.sha256).hexdigest()[:32]
        if not hmac.compare_digest(good, sig):
            return False
        if uid == OWNER_DISCORD:
            return True
        c = self._acc_cache.get(uid)
        if c and time.time() - c[1] < (600 if c[0] else 60):
            return c[0]
        try:
            g = self.guild()
            m = self.rest("GET", "/guilds/%s/members/%s" % (g["guild"], uid), timeout=5)
            mr = m.get("roles") or []
            ok = (bool(g.get("role")) and g["role"] in mr) or (bool(g.get("friends")) and g["friends"] in mr)
        except urllib.error.HTTPError as e:
            ok = False if e.code == 404 else (c[0] if c else False)
        except Exception:
            ok = c[0] if c else True        # Discord injoignable : on ne coupe pas un film en cours
        self._acc_cache[uid] = (ok, time.time())
        if not ok:
            self.log("accès refusé pour le compte Discord …%s (pas le rôle FLIXORA)" % uid[-4:])
        return ok

    def push_loop(self):
        """envoie au bot cloud le catalogue (pour qu'il réponde PC éteint) et « en train de regarder »"""
        last = ""
        while True:
            self._push_now.wait(30)               # toutes les 30 s, ou tout de suite quand l'adresse Internet change
            self._push_now.clear()
            if not (self.token() and self.cloud()):
                continue
            try:
                last = self._push_catalog(last)
            except Exception as e:
                self.log("catalogue non envoyé au bot (%s)" % str(e)[:80])
            try:
                self._news_redo()
            except Exception as e:
                self.log("nouveautés pas refaites (%s)" % str(e)[:80])
            try:
                self._now_watching()
            except Exception:
                pass

    _push_now = threading.Event()
    _sent_url = ""

    def push_soon(self):
        self._push_now.set()

    def _push_catalog(self, last):
        rv = reviews_summary()
        items = []
        for it in getattr(self.server.library, "local_items", None) or []:
            if it.get("type") not in ("film", "serie"):
                continue
            ss = it.get("seasons") or []
            r = rv.get(it.get("id")) or {}
            items.append({"id": it.get("id") or "", "title": it.get("title", ""), "year": it.get("year") or "", "type": it.get("type"),
                          "desc": (it.get("desc") or "")[:300], "genres": (it.get("genres") or [])[:4],
                          "added": int(it.get("added") or it.get("mtime") or 0),
                          "seasons": len(ss), "episodes": sum(len(x.get("episodes") or []) for x in ss),
                          "score": r.get("s") or 0, "votes": r.get("n") or 0, "anime": 1 if it.get("anime") else 0})
        hosts = all_hosts() + ([PUBLIC_URL] if PUBLIC_URL else [])
        doc = {"name": socket.gethostname(), "hosts": hosts, "pc": PUBLIC_URL or "", "items": items}
        blob = json.dumps(doc, ensure_ascii=False, sort_keys=True).encode("utf-8")
        h = hashlib.sha1(blob).hexdigest()
        if h == last and time.time() - self._gi.get("pushed", 0) < 6 * 3600:
            return last
        g = self.guild()
        if not g.get("data"):
            if not g.get("warned"):
                g["warned"] = True
                self.log("salon #flixora-donnees introuvable : l'adresse du PC n'est pas envoyée au bot (refais /installer)")
            return last
        m = self.rest("POST", "/channels/%s/messages" % g["data"], {"content": "Catalogue FLIXORA (%d titres)" % len(items)},
                      files=[("catalogue.json", blob, "application/json")])
        g["pushed"] = time.time()
        b = self.cfg.setdefault("discord_bot", {})
        old = b.get("data_msg")
        b["data_msg"] = m.get("id")
        save_config(self.cfg)
        if PUBLIC_URL and PUBLIC_URL != self._sent_url:
            self._sent_url = PUBLIC_URL
            self.log("✓ Adresse Internet envoyée au bot : " + PUBLIC_URL)
        if old:
            try:
                self.rest("DELETE", "/channels/%s/messages/%s" % (g["data"], old))
            except Exception:
                pass
        return h

    def _now_watching(self):
        """« En ce moment sur FLIXORA » : supprimé pour de bon (math_0235 n'en veut pas).
        On efface juste l'ancien message s'il est encore dans le salon, et on n'en envoie plus jamais."""
        b = self.cfg.setdefault("discord_bot", {})
        mid, ch = b.get("watch_msg"), self.channel_id()
        if mid and ch:
            try:
                self.rest("DELETE", "/channels/%s/messages/%s" % (ch, mid))
            except Exception:
                pass
        if mid or b.get("watch_txt"):
            b["watch_msg"], b["watch_txt"] = None, ""
            save_config(self.cfg)
        return
        lines = []
        for v in self.server.active_streams(90):
            who = v.get("who") or "Quelqu'un"
            lines.append("▶️ **%s** regarde **%s**" % (re.sub(r"^(PC|Téléphone) de ", "", str(who)).split(" (")[0],
                                                        self.server.video_title(v.get("vid")) or "un film"))
        text = ("📺 **En ce moment sur FLIXORA**\n" + "\n".join(lines[:10])) if lines else ""
        mid = b.get("watch_msg")
        if text == b.get("watch_txt"):
            return
        ch = self.channel_id()
        if text and mid:
            try:
                self.rest("PATCH", "/channels/%s/messages/%s" % (ch, mid), {"content": text})
            except Exception:
                mid = None
        if text and not mid:
            try:
                mid = (self.rest("POST", "/channels/%s/messages" % ch, {"content": text}) or {}).get("id")
            except Exception:
                ch = self.fix_salon()
                mid = (self.rest("POST", "/channels/%s/messages" % ch, {"content": text}) or {}).get("id") if ch else None
        if not text and mid:
            try:
                self.rest("DELETE", "/channels/%s/messages/%s" % (ch, mid))
            except Exception:
                pass
            mid = None
        b["watch_msg"], b["watch_txt"] = mid, text
        save_config(self.cfg)

    def invite_url(self):
        a = self.app_id()
        # envoyer des messages, intégrer des liens, joindre des fichiers, lire l'historique, commandes
        return ("https://discord.com/oauth2/authorize?client_id=%s&scope=bot+applications.commands&permissions=116736" % a) if a else ""

    def log(self, t):
        self.server.event("Bot Discord : " + t)

    # ---- marche / arrêt
    def restart(self):
        self.stop()
        if self.token():
            self.thread = threading.Thread(target=self._run, daemon=True)
            self.thread.start()

    def stop(self):
        c, lp = self.client, self.loop
        if c and lp:
            try:
                import asyncio
                asyncio.run_coroutine_threadsafe(c.close(), lp).result(10)
            except Exception:
                pass
        self.client = self.loop = None
        self.state = "Arrêté"

    def _run(self):
        import asyncio
        try:
            self.state = "Installation…"
            discord = pip_module("discord", "discord.py", self.log)
        except Exception as e:
            self.state = "discord.py impossible à installer"
            self.log("discord.py impossible à installer (%s)" % str(e)[:80])
            return
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        intents = discord.Intents.default()
        client = discord.Client(intents=intents)
        tree = discord.app_commands.CommandTree(client)
        self.client = client
        self.d = discord
        self._commands(tree)

        @client.event
        async def on_ready():
            self.name = str(client.user)
            self.state = "En ligne (%s)" % self.name
            self.log("en ligne en tant que %s" % self.name)
            if not self.cloud():          # sur le cloud, c'est le bot Vercel qui gère panneau et commandes
                try:
                    ch = await self._channel()
                    if ch and ch.guild:
                        tree.copy_global_to(guild=ch.guild)
                        await tree.sync(guild=ch.guild)        # commandes tout de suite dans ton serveur
                    await tree.sync()
                except Exception as e:
                    self.log("commandes non enregistrées (%s)" % str(e)[:80])
                await self._panel()
            try:                                    # le logo FLIXORA comme photo du bot (une seule fois par logo)
                logo = web_files()[1]
                hsh = hashlib.sha1(logo).hexdigest()[:12]
                b = self.cfg.setdefault("discord_bot", {})
                if logo and b.get("avatar") != hsh:
                    await client.user.edit(avatar=logo)
                    b["avatar"] = hsh
                    save_config(self.cfg)
                    self.log("photo du bot mise au logo FLIXORA")
            except Exception as e:
                self.log("photo du bot non changée (%s)" % str(e)[:60])
            if not getattr(self, "_announcing", False):
                self._announcing = True
                client.loop.create_task(self._announce_loop())

        @client.event
        async def on_interaction(inter):
            if inter.type != discord.InteractionType.component and inter.type != discord.InteractionType.modal_submit:
                return
            cid = (inter.data or {}).get("custom_id", "")
            try:
                await self._component(inter, cid)
            except Exception as e:
                self.log("erreur bouton : %s" % str(e)[:120])
                try:
                    if not inter.response.is_done():
                        await inter.response.send_message("Oups, une erreur est survenue. Réessaie.", ephemeral=True)
                except Exception:
                    pass

        try:
            self.state = "Connexion…"
            self.loop.run_until_complete(client.start(self.token()))
        except discord.LoginFailure:
            self.state = "Jeton refusé par Discord"
            self.log("jeton refusé : vérifie le jeton du bot (Discord Developer Portal → Bot → Reset Token)")
        except Exception as e:
            self.state = "Arrêté (%s)" % str(e)[:60]
            self.log("arrêté : %s" % str(e)[:120])
        finally:
            try:
                self.loop.close()
            except Exception:
                pass

    # ---- outils
    async def _channel(self):
        cid = self.channel_id()
        if not cid or not self.client:
            return None
        ch = self.client.get_channel(cid)
        if ch is None:
            try:
                ch = await self.client.fetch_channel(cid)
            except Exception:
                new = await asyncio.get_event_loop().run_in_executor(None, self.fix_salon)
                try:
                    ch = await self.client.fetch_channel(new) if new else None
                except Exception:
                    ch = None
                if ch is None:
                    self.log("salon %s introuvable : choisis un autre salon dans les réglages du bot" % cid)
                    return None
        return ch

    def _items(self):
        return [it for it in (self.server.library.catalog.get("items") or []) if it.get("kind") not in ("music", "clip")]

    def _poster(self, it, name):
        p = self.server.library.images.get(it.get("id"))
        if p and os.path.isfile(p):
            return self.d.File(p, filename=name)
        return None

    def _card(self, it, big=True):
        d = self.d
        kind = "Série" if it.get("type") == "serie" else "Film"
        e = d.Embed(title=it.get("title", "?"), color=self.RED, description=(it.get("desc") or "")[:350] or None)
        bits = [kind]
        if it.get("year"):
            bits.append(str(it["year"]))
        if it.get("type") == "serie":
            ss = it.get("seasons") or []
            ne = sum(len(s.get("episodes") or []) for s in ss)
            bits.append("%d saison%s · %d épisodes" % (len(ss), "s" if len(ss) > 1 else "", ne))
        rv = reviews_summary().get(it.get("id"))
        if rv and rv.get("n"):
            bits.append("👍 %d %% (%d avis)" % (rv["s"], rv["n"]))
        e.set_footer(text=" · ".join(bits) + "  —  FLIXORA")
        return e

    def _has_access(self, uid):
        acc = (self.cfg.get("discord_access") or {}).get(str(uid))
        return bool(acc and acc.get("key") in (self.cfg.get("keys") or {}))

    def _code_for(self, uid, who):
        import base64
        acc = self.cfg.setdefault("discord_access", {})
        a = acc.get(str(uid))
        if not a or a.get("key") not in (self.cfg.get("keys") or {}):
            k = self.server.new_key(who, "invite")
            self.cfg["keys"][k]["discord"] = str(uid)
            a = acc[str(uid)] = {"key": k, "who": who, "t": time.time()}
            save_config(self.cfg)
        data = json.dumps({"h": all_hosts(), "c": a["key"], "n": socket.gethostname()}, separators=(",", ":"))
        return "FLIXORA-" + base64.urlsafe_b64encode(data.encode("utf-8")).decode().rstrip("=")

    def _panel_view(self):
        d = self.d
        v = d.ui.View(timeout=None)
        v.add_item(d.ui.Button(label="Demander l'accès", emoji="🎬", style=d.ButtonStyle.danger, custom_id="flx:acces"))
        v.add_item(d.ui.Button(label="Nouveautés", emoji="🆕", style=d.ButtonStyle.secondary, custom_id="flx:new"))
        v.add_item(d.ui.Button(label="Chercher un titre", emoji="🔎", style=d.ButtonStyle.secondary, custom_id="flx:search"))
        v.add_item(d.ui.Button(label="Mieux notés", emoji="⭐", style=d.ButtonStyle.secondary, custom_id="flx:top"))
        return v

    def _panel_embed(self):
        d = self.d
        items = self._items()
        nf = sum(1 for i in items if i.get("type") != "serie")
        e = d.Embed(title="FLIXORA", color=self.RED,
                    description="Films et séries en streaming, sur téléphone (appli Android) et dans le navigateur (FLIXORA Web).\n\n"
                                "🎬 **Demander l'accès** : ta demande part en privé, tu reçois ton code si elle est acceptée.\n"
                                "🆕 **Nouveautés** : les derniers ajouts.\n"
                                "🔎 **Chercher un titre** : voir si un film ou une série est dispo.\n"
                                "⭐ **Mieux notés** : ce que les spectateurs préfèrent.")
        e.add_field(name="Catalogue", value="%d films · %d séries" % (nf, len(items) - nf))
        e.set_footer(text="Accès privé, sur invitation uniquement")
        return e

    async def _panel(self):
        ch = await self._channel()
        if not ch:
            return
        mid = (self.cfg.get("discord_bot") or {}).get("panel")
        if mid:
            try:
                m = await ch.fetch_message(int(mid))
                await m.edit(embed=self._panel_embed(), view=self._panel_view())
                return
            except Exception:
                pass
        try:
            m = await ch.send(embed=self._panel_embed(), view=self._panel_view())
            self.cfg.setdefault("discord_bot", {})["panel"] = str(m.id)
            save_config(self.cfg)
            self.log("panneau publié dans #%s" % getattr(ch, "name", ch.id))
        except Exception as e:
            self.log("impossible d'écrire dans le salon (%s) : donne-lui la permission « Envoyer des messages »" % str(e)[:60])

    async def _announce_loop(self):
        import asyncio
        while self.client and not self.client.is_closed():
            try:
                await self._announce()
            except Exception as e:
                self.log("annonce impossible (%s)" % str(e)[:80])
            await asyncio.sleep(120)

    def _protect(self):
        """🔒 protection du serveur Discord (toutes les heures, sans attendre /installer) :
        @everyone garde le strict minimum, les rôles inconnus perdent les pouvoirs dangereux,
        et les coulisses (staff, logs, flixora-demandes, flixora-donnees) sont invisibles pour les membres.
        flixora-donnees (l'adresse du PC) : seulement math_0235 et le bot."""
        b = self.cfg.setdefault("discord_bot", {})
        if time.time() - b.get("protect_t", 0) < 3600:
            return
        g = self.guild()
        gid = g.get("guild")
        if not gid:
            return
        me = str((self.rest("GET", "/users/@me") or {}).get("id") or "")
        owner = "1538670851900309545"
        V, SEND, THREADS, INVITE = 1 << 10, 1 << 11, 1 << 35, 1 << 0
        base = (1 << 10) | (1 << 16) | (1 << 6) | (1 << 11) | (1 << 14) | (1 << 15) | (1 << 31) | (1 << 38) | (1 << 20) | (1 << 21) | (1 << 9) | (1 << 25) | (1 << 26)
        danger = (1 << 3) | (1 << 4) | (1 << 5) | (1 << 28) | (1 << 29) | (1 << 2) | (1 << 1) | (1 << 17) | (1 << 13)
        roles = self.rest("GET", "/guilds/%s/roles" % gid) or []
        staff_names = ("fondateur", "administrateur", "projectionniste")
        staff = [r["id"] for r in roles if any(n in r.get("name", "").lower() for n in staff_names)]
        proj = [r["id"] for r in roles if "projectionniste" in r.get("name", "").lower()]
        fixed = 0
        for r in roles:
            pm = int(r.get("permissions") or 0)
            try:
                if r["id"] == gid:
                    if pm != base:
                        self.rest("PATCH", "/guilds/%s/roles/%s" % (gid, gid), {"permissions": str(base)})
                        fixed += 1
                elif not r.get("managed") and r["id"] not in staff and pm & danger:
                    self.rest("PATCH", "/guilds/%s/roles/%s" % (gid, r["id"]), {"permissions": str(pm & ~danger)})
                    fixed += 1
            except Exception as e:
                self.log("rôle « %s » pas réglé (%s) : mets le rôle du bot tout en haut" % (r.get("name"), str(e)[:50]))
        chans = self.rest("GET", "/guilds/%s/channels" % gid) or []
        cat = next((c for c in chans if c.get("type") == 4 and "COULISSES" in c.get("name", "").upper()), None)
        for c in chans:
            n = c.get("name", "")
            secret = n == "flixora-donnees"
            if not (secret or n == "flixora-demandes" or (cat and c.get("parent_id") == cat["id"]) or c is cat):
                continue
            ow = [{"id": gid, "type": 0, "allow": "0", "deny": str(V | SEND | THREADS | INVITE)}]
            for r in roles:
                if r["id"] != gid and r["id"] not in staff and not r.get("managed"):
                    ow.append({"id": r["id"], "type": 0, "allow": "0", "deny": str(V)})
            if not secret:
                for rid in proj:
                    ow.append({"id": rid, "type": 0, "allow": str(V | (1 << 16) | SEND), "deny": "0"})
            else:
                for rid in proj:
                    ow.append({"id": rid, "type": 0, "allow": "0", "deny": str(V)})
            if me:
                ow.append({"id": me, "type": 1, "allow": str(V | SEND | (1 << 16) | (1 << 14) | (1 << 15) | (1 << 13)), "deny": "0"})
            ow.append({"id": owner, "type": 1, "allow": str(V | SEND | (1 << 16)), "deny": "0"})
            try:
                self.rest("PATCH", "/channels/%s" % c["id"], {"permission_overwrites": ow})
                fixed += 1
            except Exception:
                pass
        b["protect_t"] = time.time()
        save_config(self.cfg)
        if fixed:
            self.log("🔒 protection du serveur Discord appliquée (%d réglage(s))" % fixed)

    def _boosts(self):
        """🚀 boosts du serveur Discord : les messages de boost vont dans 🚀・boosts (et nulle part ailleurs),
        le bot y remercie la personne, et elle reçoit un objet surprise de la Boutique FLIXORA"""
        g = self.guild()
        gid = g.get("guild")
        if not gid:
            return
        b = self.cfg.setdefault("discord_bot", {})
        chans = self.rest("GET", "/guilds/%s/channels" % gid) or []
        ch = next((c["id"] for c in chans if c.get("type") == 0 and "boost" in c.get("name", "")), None)
        if not ch:
            return
        if b.get("boost_sys") != ch:        # les messages automatiques de Discord (boosts) arrivent dans 🚀・boosts ; pas ceux des arrivées
            try:
                self.rest("PATCH", "/guilds/%s" % gid, {"system_channel_id": ch, "system_channel_flags": 1 | 4 | 8})
                b["boost_sys"] = ch
                save_config(self.cfg)
            except Exception as e:
                self.log("salon des boosts pas réglé (%s) : donne au bot la permission « Gérer le serveur »" % str(e)[:60])
        seen = b.setdefault("boosted", {})
        members, after = [], "0"
        for _ in range(10):
            page = self.rest("GET", "/guilds/%s/members?limit=1000&after=%s" % (gid, after)) or []
            members += page
            if len(page) < 1000:
                break
            after = page[-1]["user"]["id"]
        changed = False
        for m in members:
            u, since = m.get("user") or {}, m.get("premium_since")
            uid = str(u.get("id") or "")
            if not since or not uid or u.get("bot") or seen.get(uid) == since:
                continue
            seen[uid] = since
            changed = True
            gifts = self.cfg.setdefault("boost_gifts", {})
            gifts[uid] = int(gifts.get(uid) or 0) + 1
            name = m.get("nick") or u.get("global_name") or u.get("username") or "toi"
            av = ("https://cdn.discordapp.com/avatars/%s/%s.png?size=256" % (uid, u["avatar"])) if u.get("avatar") else ""
            e = {"color": self.RED if isinstance(self.RED, int) else 0xFFFFFF, "title": "🚀 Merci pour ton boost, %s !" % name,
                 "description": "Grâce à toi, le serveur FLIXORA devient encore plus beau. 💜\n\n"
                                "🎁 **Ton cadeau** : un objet **surprise** de la Boutique FLIXORA (cadre, pseudo, effet ou bannière).\n"
                                "Ouvre FLIXORA (appli, PC ou site) : il t'attend, déjà dans ton inventaire.",
                 "footer": {"text": "FLIXORA · fait par math_0235"}}
            if av:
                e["thumbnail"] = {"url": av}
            try:
                self.rest("POST", "/channels/%s/messages" % ch, {"content": "<@%s>" % uid, "allowed_mentions": {"users": [uid]}, "embeds": [e]})
                self.log("boost de %s : merci posté, cadeau FLIXORA prêt" % name)
            except Exception as ex:
                self.log("merci pour le boost pas posté (%s)" % str(ex)[:60])
        if changed:
            save_config(self.cfg)

    async def _announce(self):
        items = self._items()
        if not items:
            return
        b = self.cfg.setdefault("discord_bot", {})
        seen = set(b.get("seen") or [])
        now = [it.get("id") for it in items]
        if not seen:                        # premier lancement : on ne réannonce pas tout le catalogue
            b["seen"] = now
            save_config(self.cfg)
            return
        loop = asyncio.get_event_loop()
        try:
            await loop.run_in_executor(None, self._protect)
        except Exception as e:
            self.log("protection Discord pas appliquée (%s)" % str(e)[:80])
        try:
            await loop.run_in_executor(None, self._boosts)
        except Exception as e:
            self.log("boosts pas vérifiés (%s)" % str(e)[:80])
        try:
            await loop.run_in_executor(None, self._news_fix)     # cartes sans affiche : refaites quand les infos arrivent
        except Exception as e:
            self.log("nouveautés à compléter (%s)" % str(e)[:80])
        # on attend que l'affiche et les infos soient trouvées sur Internet (30 min au plus)
        # un titre déjà là (juste déplacé ou renommé de dossier, ex : rangé dans « Animés ») n'est jamais réannoncé
        seen_t = set(b.get("seen_t") or [])
        if not seen_t:
            seen_t = set(norm(it.get("title", "")) for it in items if it.get("id") in seen)
        moved = [it for it in items if it.get("id") not in seen and norm(it.get("title", "")) in seen_t]
        for it in moved:
            seen.add(it.get("id"))
        new = [it for it in items if it.get("id") not in seen and self._news_ready(it)][:5]
        b["seen_t"] = sorted(seen_t | set(norm(it.get("title", "")) for it in new))
        if moved and not new:
            b["seen"] = list(seen & set(now))
            save_config(self.cfg)
        if not new:
            return
        for it in new:
            try:
                await loop.run_in_executor(None, self._post_new, it)
            except Exception as e:
                self.log("nouveauté non annoncée (%s)" % str(e)[:80])
            seen.add(it.get("id"))
        b["seen"] = list(seen & set(now) | set(x.get("id") for x in new))
        save_config(self.cfg)
        try:
            await self._panel()
        except Exception:
            pass

    def _news_redo(self):
        """une seule fois : retire les anciennes cartes « Nouveau sur FLIXORA ! » de ✨・nouveautés
        et les remet avec la nouvelle carte (ton affiche, titre, genres, sortie, résumé, bouton Regarder)"""
        b = self.cfg.setdefault("discord_bot", {})
        if b.get("news_v2"):
            return
        g = self.guild()
        chans = self.rest("GET", "/guilds/%s/channels" % g["guild"]) or []
        ch = next((c["id"] for c in chans if c.get("name") == "✨・nouveautés"), None)
        if not ch:
            return
        me = (self.rest("GET", "/users/@me") or {}).get("id")
        old, before = [], ""
        for _ in range(10):
            page = self.rest("GET", "/channels/%s/messages?limit=100%s" % (ch, "&before=" + before if before else "")) or []
            if not page:
                break
            for m in page:
                if (m.get("author") or {}).get("id") == me:
                    old.append(m)
            before = page[-1]["id"]
            if len(page) < 100:
                break
        titles = []
        for m in old:
            for e in m.get("embeds") or []:
                t = (e.get("title") or "").replace("🆕 Nouveau sur FLIXORA : ", "")
                if t and t not in ("Nouveau film disponible !", "Nouvelle série disponible !") and t not in titles:
                    titles.append(t)
        for m in old:
            try:
                self.rest("DELETE", "/channels/%s/messages/%s" % (ch, m["id"]))
                time.sleep(0.4)
            except Exception:
                pass
        items = self._items()
        by = {norm(it.get("title", "")): it for it in items}
        again = [by[norm(t)] for t in reversed(titles) if norm(t) in by]     # du plus ancien au plus récent
        for it in again:
            try:
                self._post_new(it)
                time.sleep(1)
            except Exception as e:
                self.log("nouveauté « %s » pas reposée (%s)" % (it.get("title"), str(e)[:60]))
        b["news_v2"] = True
        save_config(self.cfg)
        self.log("Nouveautés Discord refaites : %d ancienne(s) carte(s) retirée(s), %d remise(s) avec ton affiche" % (len(old), len(again)))

    def _news_ready(self, it):
        p = self.server.library.images.get(it.get("id"))
        if p and os.path.isfile(p):
            return True
        added = float(it.get("added") or 0)
        added = added / 1000 if added > 1e12 else added
        return not added or time.time() - added > 1800

    def _news_fix(self):
        """cartes de ✨・nouveautés postées sans affiche : refaites (sans re-notifier) dès que l'affiche est trouvée"""
        g = self.guild()
        chans = self.rest("GET", "/guilds/%s/channels" % g["guild"]) or []
        ch = next((c["id"] for c in chans if c.get("name") == "✨・nouveautés"), None)
        if not ch:
            return
        me = (self.rest("GET", "/users/@me") or {}).get("id")
        by = {norm(it.get("title", "")): it for it in self._items()}
        done = 0
        for m in self.rest("GET", "/channels/%s/messages?limit=40" % ch) or []:
            if done >= 3 or (m.get("author") or {}).get("id") != me:
                continue
            e = (m.get("embeds") or [{}])[0]
            if e.get("image") or e.get("thumbnail"):
                continue
            mt = re.search(r"\*\*Titre :\*\* (.+)", e.get("description") or "")
            it = by.get(norm(mt.group(1).strip())) if mt else None
            p = it and self.server.library.images.get(it.get("id"))
            if not it or not p or not os.path.isfile(p):
                continue
            self.rest("DELETE", "/channels/%s/messages/%s" % (ch, m["id"]))
            self._post_new(it, ping=False)
            done += 1
            time.sleep(1)
        if done:
            self.log("Nouveautés Discord : %d carte(s) complétée(s) avec l'affiche" % done)

    def _post_new(self, it, ping=True):
        """carte « Nouveau film / Nouvelle série disponible ! » dans ✨・nouveautés, avec TON affiche (façon HeiwaStream)"""
        g = self.guild()
        gid = g.get("guild")
        chans = self.rest("GET", "/guilds/%s/channels" % gid) if gid else []
        ch = next((c["id"] for c in chans or [] if c.get("name") == "✨・nouveautés"), None) or \
            next((c["id"] for c in chans or [] if "nouveaut" in c.get("name", "") and c.get("type") in (0, 5)), None) or self.channel_id()
        if not ch:
            return
        roles = self.rest("GET", "/guilds/%s/roles" % gid) if gid else []
        ping = next((r["id"] for r in roles or [] if r.get("name") == "🔔 Nouveautés"), None) if ping else None
        serie = it.get("type") == "serie"
        lines = ["**Titre :** %s" % it.get("title", "?")]
        if it.get("genres"):
            lines.append("**Genres :** %s" % ", ".join((it.get("genres") or [])[:4]))
        if it.get("year"):
            lines.append("**Sortie :** %s" % it["year"])
        if serie:
            ss = it.get("seasons") or []
            ne = sum(len(x.get("episodes") or []) for x in ss)
            lines.append("**Saisons :** %d · %d épisode%s" % (len(ss), ne, "s" if ne > 1 else ""))
        desc = (it.get("desc") or "").strip()
        if desc:
            desc = desc if len(desc) <= 330 else desc[:330].rsplit(" ", 1)[0] + "…"
            lines.append("")
            lines.append("\n".join("> " + x for x in desc.splitlines() if x.strip()))
        e = {"color": self.RED, "author": {"name": "FLIXORA", "icon_url": "https://flixora-bot-discord.vercel.app/icone.png"},
             "title": "Nouvelle série disponible !" if serie else "Nouveau film disponible !",
             "description": "\n".join(lines), "footer": {"text": "Ajouté par math_0235"},
             "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        body = {"content": ("<@&%s>" % ping) if ping else "", "allowed_mentions": {"roles": [ping] if ping else []}, "embeds": [e],
                "components": [{"type": 1, "components": [{"type": 2, "style": 2, "label": "Regarder la série" if serie else "Regarder le film",
                                                           "custom_id": "flx:watch:" + str(it.get("id", ""))[:60], "emoji": {"name": "▶️"}}]}]}
        files = None
        p = self.server.library.images.get(it.get("id"))
        if p and os.path.isfile(p) and os.path.getsize(p) < 8 * 1024 * 1024:
            ext = os.path.splitext(p)[1].lower().lstrip(".") or "jpg"
            ext = ext if ext in ("jpg", "jpeg", "png", "webp") else "jpg"
            with open(p, "rb") as f:
                files = [("affiche." + ext, f.read(), "image/" + ("jpeg" if ext == "jpg" else ext))]
            e["image"] = {"url": "attachment://affiche." + ext}
        self.rest("POST", "/channels/%s/messages" % ch, body, files=files)

    def _search(self, q):
        qn = norm(q)
        if not qn:
            return []
        items = self._items()
        exact = [i for i in items if norm(i.get("title", "")) == qn]
        part = [i for i in items if qn in norm(i.get("title", "")) and i not in exact]
        fuzzy = sorted([i for i in items if i not in exact and i not in part and similar(q, i.get("title", "")) >= 0.6],
                       key=lambda i: -similar(q, i.get("title", "")))
        return (exact + part + fuzzy)[:5]

    async def _send_cards(self, inter, items, title, empty):
        if not items:
            return await inter.response.send_message(empty, ephemeral=True)
        embeds, files = [], []
        for n, it in enumerate(items[:6]):
            e = self._card(it, big=False)
            f = self._poster(it, "p%d.jpg" % n)
            if f:
                e.set_thumbnail(url="attachment://p%d.jpg" % n)
                files.append(f)
            embeds.append(e)
        await inter.response.send_message(content="**%s**" % title, embeds=embeds, files=files, ephemeral=True)

    async def show_new(self, inter):
        items = sorted(self._items(), key=lambda i: -(i.get("added") or 0))[:6]
        await self._send_cards(inter, items, "🆕 Les derniers ajouts sur FLIXORA", "Le catalogue est vide pour l'instant.")

    async def show_top(self, inter):
        rv = reviews_summary()
        items = sorted([i for i in self._items() if (rv.get(i.get("id")) or {}).get("n")],
                       key=lambda i: -(rv[i["id"]]["s"] * 10 + rv[i["id"]]["n"]))[:6]
        await self._send_cards(inter, items, "⭐ Les mieux notés sur FLIXORA", "Personne n'a encore noté de titre. Les notes se donnent dans l'appli (👍 Noter).")

    async def search(self, inter, q):
        res = self._search(q)
        await self._send_cards(inter, res, "🔎 « %s »" % q[:60],
                               "❌ « %s » n'est pas (encore) sur FLIXORA." % q[:60])

    async def ask_access(self, inter):
        d = self.d
        u = inter.user
        if str(u.id) == OWNER_DISCORD:
            code = self._code_for(u.id, str(u))
            return await inter.response.send_message("Tu es le propriétaire. Ton code (garde-le pour toi) :\n```%s```" % code, ephemeral=True)
        if self._has_access(u.id):
            try:
                await u.send(embed=self._welcome(u, self._code_for(u.id, str(u))))
                return await inter.response.send_message("✅ Tu as déjà accès : je t'ai renvoyé ton code en message privé.", ephemeral=True)
            except Exception:
                return await inter.response.send_message("✅ Tu as déjà accès. Ouvre tes messages privés pour que je puisse te renvoyer ton code.", ephemeral=True)
        pend = self.cfg.setdefault("discord_pending", {})
        if str(u.id) in pend and time.time() - pend[str(u.id)] < 24 * 3600:
            return await inter.response.send_message("⏳ Ta demande est déjà envoyée, attends la réponse.", ephemeral=True)
        try:
            owner = await self.client.fetch_user(int(OWNER_DISCORD))
            e = d.Embed(title="Nouvelle demande d'accès à FLIXORA", color=self.RED,
                        description="**%s** (%s) veut regarder tes films et séries.\nCompte créé le %s · depuis **%s**." % (
                            u.display_name, u.name, u.created_at.strftime("%d/%m/%Y"), inter.guild.name if inter.guild else "?"))
            e.set_thumbnail(url=u.display_avatar.url)
            v = d.ui.View(timeout=None)
            v.add_item(d.ui.Button(label="Accepter", emoji="✅", style=d.ButtonStyle.success, custom_id="flx:ok:%d" % u.id))
            v.add_item(d.ui.Button(label="Refuser", emoji="✖️", style=d.ButtonStyle.secondary, custom_id="flx:no:%d" % u.id))
            await owner.send(embed=e, view=v)
        except Exception as ex:
            self.log("impossible de t'envoyer la demande en privé (%s)" % str(ex)[:80])
            return await inter.response.send_message("Impossible d'envoyer ta demande pour l'instant, réessaie plus tard.", ephemeral=True)
        pend[str(u.id)] = time.time()
        save_config(self.cfg)
        self.log("demande d'accès de %s" % u.name)
        await inter.response.send_message("📨 Demande envoyée ! Tu recevras ta réponse en message privé (laisse-les ouverts).", ephemeral=True)

    def _welcome(self, u, code):
        d = self.d
        e = d.Embed(title="🎉 Bienvenue sur FLIXORA !", color=self.RED,
                    description="Ton accès est accepté. Voici ton code personnel (ne le partage pas) :\n```%s```" % code)
        e.add_field(name="📱 Sur téléphone (Android)",
                    value="[Télécharger FLIXORA.apk](https://github.com/%s/releases/latest/download/FLIXORA.apk) → "
                          "ouvre l'appli → « J'ai un code d'invitation » → colle le code." % REPO, inline=False)
        e.add_field(name="🌐 iPhone, Mac, PC, tablette",
                    value="[FLIXORA Web](%s) → « Se connecter avec Discord »." % "https://flixora-bot-discord.vercel.app/", inline=False)
        return e

    async def _component(self, inter, cid):
        d = self.d
        if cid == "flx:acces":
            return await self.ask_access(inter)
        if cid == "flx:new":
            return await self.show_new(inter)
        if cid == "flx:top":
            return await self.show_top(inter)
        if cid == "flx:search":
            m = d.ui.Modal(title="Chercher sur FLIXORA", custom_id="flx:searchq")
            m.add_item(d.ui.TextInput(label="Titre du film ou de la série", custom_id="q", max_length=80))
            return await inter.response.send_modal(m)
        if cid == "flx:searchq":
            q = ""
            for row in (inter.data or {}).get("components", []):
                for c in row.get("components", []):
                    if c.get("custom_id") == "q":
                        q = c.get("value", "")
            return await self.search(inter, q)
        if cid.startswith(("flx:ok:", "flx:no:")):
            if str(inter.user.id) != OWNER_DISCORD:
                return await inter.response.send_message("Seul le propriétaire peut répondre.", ephemeral=True)
            uid = int(cid.split(":")[2])
            self.cfg.setdefault("discord_pending", {}).pop(str(uid), None)
            try:
                user = await self.client.fetch_user(uid)
            except Exception:
                user = None
            who = user.display_name if user else str(uid)
            if cid.startswith("flx:ok:"):
                code = self._code_for(uid, who)
                sent = False
                if user:
                    try:
                        await user.send(embed=self._welcome(user, code))
                        sent = True
                    except Exception:
                        pass
                self.log("accès accepté pour %s" % who)
                await inter.response.edit_message(content="✅ **Accepté** : %s a reçu son code en privé." % who if sent else
                                                  "✅ **Accepté**, mais ses messages privés sont fermés. Envoie-lui ce code toi-même :\n```%s```" % code,
                                                  view=None)
            else:
                save_config(self.cfg)
                if user:
                    try:
                        await user.send("Désolé, ta demande d'accès à FLIXORA n'a pas été acceptée.")
                    except Exception:
                        pass
                await inter.response.edit_message(content="✖️ **Refusé** : %s." % who, view=None)

    def _commands(self, tree):
        d = self.d
        bot = self

        @tree.command(name="flixora", description="Le panneau FLIXORA : accès, nouveautés, recherche")
        async def c_panel(inter: d.Interaction):
            await inter.response.send_message(embed=bot._panel_embed(), view=bot._panel_view(), ephemeral=True)

        @tree.command(name="film", description="Chercher un film ou une série sur FLIXORA")
        @d.app_commands.describe(titre="Le titre à chercher")
        async def c_film(inter: d.Interaction, titre: str):
            await bot.search(inter, titre)

        @tree.command(name="nouveautes", description="Les derniers films et séries ajoutés sur FLIXORA")
        async def c_new(inter: d.Interaction):
            await bot.show_new(inter)

        @tree.command(name="acces", description="Demander l'accès à FLIXORA")
        async def c_acc(inter: d.Interaction):
            await bot.ask_access(inter)

        @tree.command(name="retirer", description="(Propriétaire) Retirer l'accès FLIXORA de quelqu'un")
        async def c_rm(inter: d.Interaction, membre: d.User):
            if str(inter.user.id) != OWNER_DISCORD:
                return await inter.response.send_message("Seul le propriétaire peut faire ça.", ephemeral=True)
            a = (bot.cfg.get("discord_access") or {}).pop(str(membre.id), None)
            bot.cfg.setdefault("removed", {})[str(membre.id)] = {"who": membre.display_name, "t": int(time.time())}
            save_config(bot.cfg)
            if a:
                (bot.cfg.get("keys") or {}).pop(a.get("key"), None)
                save_config(bot.cfg)
                bot.log("accès retiré à %s" % membre.name)
                return await inter.response.send_message("🚫 Accès retiré à %s." % membre.display_name, ephemeral=True)
            await inter.response.send_message("%s n'avait pas d'accès par le bot." % membre.display_name, ephemeral=True)


class FlixoraServer:
    def __init__(self, on_event=None, on_stats=None):
        self.cfg = load_config()
        save_config(self.cfg)
        prepare_folder(self.cfg["folder"])
        make_desktop_shortcut(self.cfg["folder"])
        self.library = Library(self)
        self.on_event = on_event
        self.on_stats = on_stats
        Handler.app = self
        self.bot = DiscordBot(self)
        threading.Thread(target=self.bot.push_loop, daemon=True).start()
        self.httpd = None
        self.pairs = {}          # demande -> {name, ip, state: wait/ok/no}
        self.sending = {}        # fichiers en cours d'envoi au téléphone
        self.aliases = {}
        try:
            with open(os.path.join(self.library.cache_dir, "alias.json"), "r", encoding="utf-8") as f:
                self.aliases = json.load(f)
        except Exception:
            pass
        self.upscaler = None
        self.light = None
        self.on_pair = None      # appelé avec (req, name, ip) pour afficher « Accepter ? »
        self.on_pick_folder = None
        self.last_phone = None
        self.phones = dict(self.cfg.get("phones") or {})   # nom → [dernier contact, adresse]
        # statistiques en direct (tableau de bord)
        self.started = time.time()
        self.peers = Peers(self)
        self.dav = DavSites(self)
        self.links = LinkFilms(self)
        self.usb = UsbDrives(self)
        self.intros = IntroFinder(self)
        self.extraits = Extraits(self)
        self.tvhls = TvHls(self)
        self.tx_bytes = 0                 # octets envoyés depuis le démarrage
        self.streams = {}                 # (ip, vidéo) → {"vid", "ip", "who", "since", "last", "bytes"}
        self.accounts = dict(self.cfg.get("accounts") or {})  # id Discord → nom, téléphone, dernier contact

    # ---- données de l'appli PC (progression, ma liste, tickets…)
    STORE_KEYS = ("progress", "mylist", "fun")

    def _store_path(self, key, acc=""):
        # chaque compte a son fichier ; sans compte : l'ancien fichier commun
        if acc:
            return os.path.join(self.library.cache_dir, "appli_%s_%s.json" % (key, acc))
        return os.path.join(self.library.cache_dir, "appli_%s.json" % key)

    def store_get(self, key, acc=""):
        if key not in self.STORE_KEYS:
            return {}
        path = self._store_path(key, acc)
        if acc and acc == self.cfg.get("owner_acc") and not os.path.isfile(path):
            path = self._store_path(key, "")          # le propriétaire reprend ses anciennes données
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {} if key != "mylist" else []

    def store_set(self, key, data, acc=""):
        if key not in self.STORE_KEYS:
            return
        if key == "progress" and isinstance(data, dict):
            # même compte sur téléphone et PC : chaque film garde la position la plus récente, d'où qu'elle vienne
            with _STORE_LOCK:
                cur = self.store_get("progress", acc)
                if not isinstance(cur, dict):
                    cur = {}
                for vid, v in data.items():
                    old = cur.get(vid)
                    if not isinstance(v, dict):
                        continue
                    if not isinstance(old, dict) or (v.get("t") or 0) >= (old.get("t") or 0):
                        cur[vid] = v
                data = cur
                self._store_write(key, data, acc)
            return
        with _STORE_LOCK:
            self._store_write(key, data, acc)
        if key == "fun" and acc and isinstance(data, dict):
            a = self.accounts.get(acc)
            if a is not None and a.get("tickets") != data.get("tickets"):
                a["tickets"] = data.get("tickets")
                self.save_accounts()

    def _store_write(self, key, data, acc):
        try:
            path = self._store_path(key, acc)
            tmp = path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f)
            os.replace(tmp, path)
        except Exception:
            pass

    # ---- comptes (connexion Discord sur chaque téléphone)
    def account_blocked(self, acc):
        return bool((self.accounts.get(acc) or {}).get("blocked"))

    def account_key_ok(self, acc, key):
        """comptes e-mail : le premier mot de passe utilisé devient celui du compte (le PC n'en garde que l'empreinte)"""
        key = re.sub(r"[^0-9a-f]", "", key.lower())[:64]
        if not key:
            return True             # compte Discord : Discord a déjà vérifié la personne
        a = self.accounts.setdefault(acc, {})
        if not a.get("key"):
            a["key"] = key
            a["mail"] = True
            self.save_accounts()
            return True
        return a["key"] == key

    # ---- comptes e-mail (sans Discord) : le propriétaire accepte chaque nouveau compte
    def mail_secret(self):
        if not self.cfg.get("mail_secret"):
            self.cfg["mail_secret"] = secrets.token_hex(32)
            save_config(self.cfg)
        return self.cfg["mail_secret"]

    def mail_accounts(self):
        return self.cfg.setdefault("mail_acc", {})

    def mail_code(self, aid):
        return "ml:%s:%s" % (aid, hmac.new(self.mail_secret().encode(), aid.encode(), hashlib.sha256).hexdigest()[:32])

    def mail_by_id(self, aid):
        for em, a in self.mail_accounts().items():
            if a.get("id") == aid:
                return em, a
        return None, None

    def mail_ok(self, code):
        try:
            _, aid, sig = code.split(":", 2)
        except ValueError:
            return False
        good = hmac.new(self.mail_secret().encode(), aid.encode(), hashlib.sha256).hexdigest()[:32]
        if len(sig) < 32 or not hmac.compare_digest(good, sig):
            return False
        em, a = self.mail_by_id(aid)
        return bool(a) and a.get("state") == "ok" and not self.account_blocked(aid)

    @staticmethod
    def _pw_hash(pw, salt):
        return hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), bytes.fromhex(salt), 200000).hex()

    def mail_register(self, email, pw, name):
        em, err = mail_check(email)
        if not em:
            return {"error": err}
        err = pass_check(pw, em)
        if err:
            return {"error": err}
        accs = self.mail_accounts()
        if em in accs and accs[em].get("state") in ("ok", "wait"):
            return {"error": "Un compte existe déjà avec cette adresse. Connecte-toi."}
        if sum(1 for a in accs.values() if a.get("state") == "wait") >= 30:
            return {"error": "Trop de demandes en attente. Réessaie plus tard."}
        name = re.sub(r"[\x00-\x1f<>]", "", name or "").strip()[:32] or em.split("@")[0][:32]
        salt = secrets.token_hex(16)
        accs[em] = {"id": mail_id(em), "name": name, "salt": salt, "hash": self._pw_hash(pw, salt), "state": "wait", "t": int(time.time())}
        save_config(self.cfg)
        self.event("📧 Nouvelle demande de compte : %s (%s) — accepte-la dans « Invités » ou sur Discord" % (name, em))
        threading.Thread(target=self.mail_dm, args=(em,), daemon=True).start()
        return {"ok": True, "wait": True}

    def mail_dm_pending(self):
        """au démarrage : les demandes encore en attente qui n'ont pas reçu de boutons sur Discord les reçoivent"""
        time.sleep(40)
        for em, a in list(self.mail_accounts().items()):
            if a.get("state") == "wait" and not a.get("dm2"):
                self.mail_dm(em)
                time.sleep(2)

    # ---------------------------------------------------------------- Demandes de films (façon HeiwaStream)
    def _requests(self):
        return self.cfg.setdefault("requests", [])

    _rq_cache = {}

    def request_search(self, q, kind=""):
        """cherche un film / une série / un animé sur Internet (Apple et TVmaze) pour la page Demandes"""
        q = re.sub(r"\s+", " ", str(q or "")).strip()[:60]
        if len(q) < 2:
            return []
        ck = (norm(q), kind)
        hit = self._rq_cache.get(ck)
        if hit and time.time() - hit[0] < 3600:
            return hit[1]
        op = self.library.online
        out, seen = [], set()
        now_y = time.gmtime().tm_year
        if kind in ("", "films"):
            try:
                url = "https://itunes.apple.com/search?" + urllib.parse.urlencode(
                    {"term": q, "media": "movie", "entity": "movie", "limit": 12, "country": "FR", "lang": "fr_fr"})
                for r in op._json(url).get("results", []):
                    t, y = r.get("trackName") or "", (r.get("releaseDate") or "")[:4]
                    k = norm(t) + y
                    if not t or k in seen:
                        continue
                    seen.add(k)
                    out.append({"t": t, "y": y, "k": "film", "img": op._big_artwork(r.get("artworkUrl100")) or "",
                                "st": "soon" if y and int(y) >= now_y else ""})
            except Exception:
                pass
        if kind in ("", "series", "animes"):
            try:
                for r in op._json("https://api.tvmaze.com/search/shows?" + urllib.parse.urlencode({"q": q}))[:12]:
                    sh = r.get("show") or {}
                    t, y = sh.get("name") or "", (sh.get("premiered") or "")[:4]
                    anime = sh.get("type") == "Animation" and (sh.get("language") == "Japanese")
                    if kind == "animes" and not anime:
                        continue
                    k = norm(t) + y
                    if not t or k in seen:
                        continue
                    seen.add(k)
                    out.append({"t": t, "y": y, "k": "anime" if anime else "serie",
                                "img": ((sh.get("image") or {}).get("original") or (sh.get("image") or {}).get("medium") or "").replace("http://", "https://"),
                                "st": "soon" if sh.get("status") == "In Development" or not y else ""})
            except Exception:
                pass
        self._rq_cache[ck] = (time.time(), out[:24])
        return out[:24]

    def request_vote(self, rid, who):
        """« Moi aussi » : on s'ajoute (ou on se retire) de ceux qui attendent ce titre"""
        for r in self._requests():
            if r.get("id") == rid:
                v = r.setdefault("votes", [r.get("who")] if r.get("who") else [])
                if who in v:
                    if who != r.get("who"):
                        v.remove(who)
                else:
                    v.append(who)
                save_config(self.cfg)
                return True
        return False

    def request_add(self, title, note, who, name, year="", kind="", img=""):
        t = re.sub(r"\s+", " ", str(title or "")).strip()[:90]
        if len(t) < 2:
            return "Écris le nom du film ou de la série."
        if not who:
            return "Compte inconnu."
        reqs = self._requests()
        y = re.sub(r"[^0-9]", "", str(year or ""))[:4]
        for r in reqs:                                      # déjà demandé : on ajoute juste sa voix
            if norm(r.get("t", "")) == norm(t) and (not y or not r.get("y") or r.get("y") == y) and r.get("st") == "wait":
                self.request_vote(r["id"], who) if who not in (r.get("votes") or [r.get("who")]) else None
                return None
        if sum(1 for r in reqs if r.get("who") == who and r.get("st") == "wait") >= 10:
            return "Tu as déjà 10 demandes en attente. Attends qu'elles soient traitées."
        img = str(img or "")
        if not img.startswith("https://") or len(img) > 400:
            img = ""
        rid = hashlib.sha1(("%s|%s|%s" % (who, t, time.time())).encode()).hexdigest()[:10]
        reqs.insert(0, {"id": rid, "t": t, "n": re.sub(r"\s+", " ", str(note or "")).strip()[:200], "who": who, "votes": [who],
                        "y": y, "k": kind if kind in ("film", "serie", "anime") else "", "img": img,
                        "name": (name or "Invité")[:40], "at": int(time.time()), "st": "wait"})
        del reqs[200:]
        save_config(self.cfg)
        self.event("🎬 Nouvelle demande : « %s » par %s" % (t, name or "un invité"))
        try:
            ch = self.bot.rest("POST", "/users/@me/channels", {"recipient_id": OWNER_DISCORD})
            self.bot.rest("POST", "/channels/%s/messages" % ch["id"], {"embeds": [{
                "color": 0xFFFFFF, "title": "🎬 Nouvelle demande sur FLIXORA",
                "description": "**%s**%s\n\nDemandé par %s. Tu la gères dans FLIXORA Server → Invités → Demandes."
                               % (t, ("\n« %s »" % reqs[0]["n"]) if reqs[0]["n"] else "", name or "un invité"),
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}]})
        except Exception:
            pass
        return None

    def request_state(self, rid, st):
        if st not in ("ok", "no", "wait", "del"):
            return False
        reqs = self._requests()
        for r in reqs:
            if r.get("id") == rid:
                if st == "del":
                    reqs.remove(r)
                else:
                    r["st"] = st
                save_config(self.cfg)
                return True
        return False

    def requests_public(self, who=""):
        """les demandes de tout le monde (sans les identifiants) ; un titre arrivé dans FLIXORA passe tout seul à « Ajouté »"""
        try:
            have = {norm(i.get("title", "")): i.get("id") for i in (self.library.local_items or [])}
        except Exception:
            have = {}
        out, changed = [], False
        for r in self._requests()[:100]:
            iid = have.get(norm(r.get("t", "")))
            if iid and r.get("st") == "wait":
                r["st"] = "ok"
                changed = True
            votes = r.get("votes") or ([r["who"]] if r.get("who") else [])
            out.append({"id": r["id"], "t": r["t"], "n": r.get("n", ""), "name": r.get("name", ""), "at": r.get("at", 0),
                        "st": r.get("st", "wait"), "mine": bool(who) and r.get("who") == who, "item": iid or "",
                        "y": r.get("y", ""), "k": r.get("k", ""), "img": r.get("img", ""), "v": len(votes),
                        "me": bool(who) and who in votes})
        if changed:
            save_config(self.cfg)
        return out

    def mail_dm(self, em):
        """message privé au propriétaire avec « Accepter / Refuser »"""
        accs = self.mail_accounts()
        if em not in accs:
            return
        name = accs[em].get("name") or em
        if True:
            try:
                ch = self.bot.rest("POST", "/users/@me/channels", {"recipient_id": OWNER_DISCORD})
                aid = accs[em]["id"]
                self.bot.rest("POST", "/channels/%s/messages" % ch["id"], {
                    "embeds": [{"color": 0xFFFFFF, "title": "📧 Nouvelle demande de compte FLIXORA",
                                "description": "**Pseudo :** %s\n**E-mail :** %s\n\nIl s'est inscrit avec un e-mail (sans Discord). Tu l'acceptes ?" % (name, em),
                                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}],
                    "components": [{"type": 1, "components": [
                        {"type": 2, "style": 3, "label": "Accepter", "emoji": {"name": "✅"}, "custom_id": "flx:mok:" + aid},
                        {"type": 2, "style": 2, "label": "Refuser", "emoji": {"name": "✖️"}, "custom_id": "flx:mno:" + aid}]}]})
                accs[em]["dm2"] = 1
                save_config(self.cfg)
            except Exception:
                pass

    def mail_login(self, email, pw):
        em = (email or "").strip().lower()
        a = self.mail_accounts().get(em)
        if not a or not hmac.compare_digest(a.get("hash", ""), self._pw_hash(pw or "", a.get("salt", "00"))):
            return {"error": "E-mail ou mot de passe faux.", "bad": True}
        if a.get("state") == "wait":
            return {"error": "Ton compte attend l'accord du propriétaire de FLIXORA. Réessaie un peu plus tard.", "wait": True}
        if a.get("state") != "ok" or self.account_blocked(a["id"]):
            return {"error": "Ce compte n'a pas accès à FLIXORA."}
        a["last"] = int(time.time())
        # le mot de passe vient d'être vérifié ici : l'ancienne empreinte du téléphone (vieille connexion e-mail) ne bloque plus
        if a["id"] in self.accounts:
            self.accounts[a["id"]].pop("key", None)
            self.accounts[a["id"]]["blocked"] = False
            self.save_accounts()
        save_config(self.cfg)
        hosts = all_hosts()
        return {"code": self.mail_code(a["id"]), "id": a["id"], "name": a.get("name") or em.split("@")[0], "email": em,
                "hosts": hosts, "srv": socket.gethostname()}

    def mail_set_state(self, email, state):
        a = self.mail_accounts().get(email)
        if not a:
            return False
        if state == "del":
            self.mail_accounts().pop(email, None)
        else:
            a["state"] = state
        for k in [k for k in (self.cfg.get("keys") or {}) if k.startswith("ml:%s:" % a["id"])] if state != "ok" else []:
            self.cfg["keys"].pop(k, None)
        save_config(self.cfg)
        return True

    def tickets_for(self, acc):
        if not acc or acc == self.cfg.get("owner_acc"):
            return self.cfg.get("tickets_cmd")
        return (self.cfg.get("tickets_acc") or {}).get(acc)

    def set_tickets(self, acc, n):
        cmd = {"id": int(time.time() * 1000), "value": n}
        if not acc or acc == self.cfg.get("owner_acc"):
            self.cfg["tickets_cmd"] = cmd
            self.library.catalog["tickets"] = cmd
        else:
            self.cfg.setdefault("tickets_acc", {})[acc] = cmd
        save_config(self.cfg)

    def save_accounts(self):
        self.cfg["accounts"] = self.accounts
        save_config(self.cfg)

    def save_aliases(self):
        try:
            with open(os.path.join(self.library.cache_dir, "alias.json"), "w", encoding="utf-8") as f:
                json.dump(self.aliases, f)
        except Exception:
            pass

    def new_pair_request(self, name, ip):
        req = "%08x" % random.getrandbits(32)
        self.pairs[req] = {"name": name, "ip": ip, "state": "wait", "t": time.time()}
        self.event("« %s » veut se relier (%s)" % (name, ip))
        # la demande peut être acceptée sur le PC OU sur le téléphone du propriétaire
        if self.on_pair:
            self.on_pair(req, name, ip)
        return req

    def pending_pairs(self):
        now = time.time()
        for r, p in list(self.pairs.items()):
            if p.get("state") == "wait" and now - p.get("t", now) > 300:
                p["state"] = "no"
        return [{"req": r, "name": p["name"], "ip": p["ip"], "t": int(p.get("t", 0))}
                for r, p in list(self.pairs.items()) if p.get("state") == "wait"]

    def invite_code(self, who="Invité"):
        """code « FLIXORA-… » avec une clé rien que pour cette personne (retirable à tout moment)"""
        import base64
        data = json.dumps({"h": all_hosts(), "c": self.new_key(who, "invite"), "n": socket.gethostname()}, separators=(",", ":"))
        return "FLIXORA-" + base64.urlsafe_b64encode(data.encode("utf-8")).decode().rstrip("=")

    def _purge_old_keys(self):
        """une seule fois : on retire TOUTES les anciennes invitations et clés. Tout le monde se connecte
        avec Discord (.exe, APK ou FLIXORA Web) ; seuls ceux acceptés sur ton serveur Discord entrent."""
        if self.cfg.get("keys_purged_v1"):
            return
        keys = self.cfg.get("keys") or {}
        old = [k for k in keys if not k.startswith("dc:")]
        for k in old:
            keys.pop(k, None)
        self.cfg["keys"] = keys
        self.cfg["keys_purged_v1"] = True
        save_config(self.cfg)
        self.event("Anciennes invitations et clés retirées : %d appareil(s) déconnecté(s). Connexion avec Discord seulement." % len(old))

    def invites(self):
        out = []
        for k, v in list((self.cfg.get("keys") or {}).items()):
            if isinstance(v, dict) and v.get("kind") == "invite":
                out.append({"id": hashlib.sha256(k.encode()).hexdigest()[:12], "who": v.get("who") or "Invité",
                            "phone": v.get("phone") or "", "acc": v.get("acc") or "", "last": int(v.get("last") or 0),
                            "t": int(v.get("t") or 0)})
        return sorted(out, key=lambda x: -(x["last"] or x["t"]))

    def _bot_setup_once(self, ver=2):
        """réenregistre les commandes du bot Discord (ex. /remettre) une fois par nouvelle version"""
        if int(self.cfg.get("bot_setup_v") or 0) >= ver:
            return
        time.sleep(120)                 # le temps que Vercel ait mis le bot à jour
        sec = (self.cfg.get("discord_bot") or {}).get("secret") or ""
        if not sec:
            return
        for _ in range(6):
            try:
                url = "https://flixora-bot-discord.vercel.app/api/setup?key=" + urllib.parse.quote(sec)
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "FLIXORA"}), timeout=60) as r:
                    txt = r.read().decode("utf-8", "replace")
                if "/remettre" in txt or "enregistrées" in txt:
                    self.cfg["bot_setup_v"] = ver
                    save_config(self.cfg)
                    self.event("✓ Bot Discord : commandes mises à jour (nouvelle : /remettre)")
                    return
            except Exception:
                pass
            time.sleep(300)

    def revoke_invite(self, iid):
        keys = self.cfg.get("keys") or {}
        for k, v in list(keys.items()):
            if hashlib.sha256(k.encode()).hexdigest()[:12] == iid:
                who = (v or {}).get("who") or "Invité"
                uid = (v or {}).get("discord") or (k.split(":")[1] if k.startswith("dc:") and k.count(":") >= 2 else "")
                if uid:
                    self.revoke_access(uid, who)          # retire aussi le rôle : sinon il revenait tout seul
                else:
                    keys.pop(k, None)
                    save_config(self.cfg)
                return who
        return None

    # ------------------------------------------------ retirer / remettre l'accès (compte Discord)
    def _who(self, uid):
        a = self.accounts.get(uid) or {}
        if a.get("name"):
            return a["name"]
        for v in (self.cfg.get("keys") or {}).values():
            if isinstance(v, dict) and (v.get("discord") == uid or v.get("acc_id") == uid) and v.get("who"):
                return v["who"]
        r = (self.cfg.get("removed") or {}).get(uid) or {}
        return r.get("who") or "Compte …" + uid[-4:]

    def revoke_access(self, uid, who=""):
        """retire l'accès pour de bon : rôle FLIXORA enlevé sur Discord, clés supprimées, noté dans « Accès retirés »"""
        uid = str(uid)
        if uid == OWNER_DISCORD or uid == str(self.cfg.get("owner_acc") or ""):
            return False
        who = who or self._who(uid)
        g = {}
        try:
            g = self.bot.guild()
            for role in (g.get("role"), g.get("friends")):
                if role:
                    try:
                        self.bot.rest("DELETE", "/guilds/%s/members/%s/roles/%s" % (g["guild"], uid, role))
                    except Exception:
                        pass
        except Exception:
            pass
        keys = self.cfg.get("keys") or {}
        for k, v in list(keys.items()):
            if k.startswith("dc:%s:" % uid) or (isinstance(v, dict) and (v.get("discord") == uid or v.get("acc_id") == uid)):
                keys.pop(k, None)
        (self.cfg.get("discord_access") or {}).pop(uid, None)
        self.cfg.setdefault("removed", {})[uid] = {"who": who, "t": int(time.time())}
        save_config(self.cfg)
        try:
            self.bot._acc_cache[uid] = (False, time.time())
        except Exception:
            pass
        return True

    def restore_access(self, uid):
        """remet l'accès : rôle FLIXORA rendu sur Discord, compte débloqué. Sa progression et ses tickets sont toujours là."""
        uid = str(uid)
        ok, err = False, ""
        try:
            g = self.bot.guild()
            if not g.get("role"):
                err = "rôle FLIXORA introuvable sur ton serveur Discord"
            else:
                self.bot.rest("PUT", "/guilds/%s/members/%s/roles/%s" % (g["guild"], uid, g["role"]))
                ok = True
        except urllib.error.HTTPError as e:
            err = "cette personne n'est plus sur ton serveur Discord" if e.code == 404 else "Discord a répondu %d" % e.code
        except Exception as e:
            err = str(e)[:80]
        if uid in self.accounts and self.accounts[uid].get("blocked"):
            self.accounts[uid]["blocked"] = False
            self.save_accounts()
            ok = True if not err else ok
        (self.cfg.get("removed") or {}).pop(uid, None)
        save_config(self.cfg)
        try:
            self.bot._acc_cache.pop(uid, None)
        except Exception:
            pass
        return ok, err

    def removed_scan(self):
        """tous ceux qui ont déjà utilisé FLIXORA mais n'y ont plus accès (rôle enlevé, compte bloqué, ou retirés)"""
        out = {}
        for uid, r in (self.cfg.get("removed") or {}).items():
            out[uid] = {"who": r.get("who") or self._who(uid), "why": "Retiré le " + time.strftime("%d/%m/%Y", time.localtime(r.get("t") or 0))}
        g = {}
        try:
            g = self.bot.guild()
        except Exception:
            pass
        ids = set(u for u in self.accounts if re.match(r"^\d{15,22}$", str(u)))
        for v in (self.cfg.get("keys") or {}).values():
            if isinstance(v, dict) and re.match(r"^\d{15,22}$", str(v.get("discord") or "")):
                ids.add(v["discord"])
        for uid in ids:
            if uid == OWNER_DISCORD or uid == str(self.cfg.get("owner_acc") or ""):
                continue
            if (self.accounts.get(uid) or {}).get("blocked"):
                out[uid] = {"who": self._who(uid), "why": "Compte bloqué"}
                continue
            if not g.get("guild") or not g.get("role"):
                continue
            try:
                m = self.bot.rest("GET", "/guilds/%s/members/%s" % (g["guild"], uid), timeout=6) or {}
                mr = m.get("roles") or []
                if g["role"] not in mr and not (g.get("friends") and g["friends"] in mr):
                    out.setdefault(uid, {"who": self._who(uid), "why": "N'a plus le rôle FLIXORA"})
                else:
                    out.pop(uid, None)                              # a de nouveau son rôle : plus retiré
                    (self.cfg.get("removed") or {}).pop(uid, None)
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    out.setdefault(uid, {"who": self._who(uid), "why": "N'est plus sur ton serveur Discord"})
            except Exception:
                pass
            time.sleep(0.15)          # doucement avec Discord
        return out

    def new_key(self, who, kind="pair"):
        """clé permanente pour un téléphone (kind : « pair » relié chez toi, « invite » invité à distance)"""
        k = secrets.token_urlsafe(18)
        keys = self.cfg.setdefault("keys", {})
        keys[k] = {"who": (who or "Téléphone")[:60], "t": time.time(), "kind": kind}
        save_config(self.cfg)
        return k

    def video_title(self, vid):
        """« Titre » ou « Série · S1:É3 Titre » pour une vidéo du catalogue"""
        for it in (self.library.catalog or {}).get("items", []):
            if it.get("id") == vid:
                return it.get("title", "?")
            for se in it.get("seasons") or []:
                for ep in se.get("episodes") or []:
                    if ep.get("id") == vid:
                        return "%s  ·  S%s:É%s" % (it.get("title", "?"), se.get("n", "?"), ep.get("n", "?"))
        return vid

    def who_is(self, ip):
        best = None
        for name, v in list(self.phones.items()):
            if len(v) > 1 and v[1] == ip and (best is None or v[0] > best[1]):
                best = (name, v[0])
        return best[0] if best else ip

    def active_streams(self, within=25):
        now = time.time()
        items = list(self.streams.items())
        for k, v in items:
            if now - v["last"] > 600:
                self.streams.pop(k, None)
        return sorted((v for k, v in items if now - v["last"] <= within), key=lambda v: v["since"])

    def see_phone(self, name, ip, acc="", acc_name=""):
        """plusieurs téléphones peuvent être reliés (le même code) : on retient chacun"""
        name = (name or "").strip()[:40] or ("Téléphone " + ip)
        if acc:
            if not self.cfg.get("owner_acc"):
                self.cfg["owner_acc"] = acc          # le premier compte connecté = le tien
            a = self.accounts.setdefault(acc, {})
            if not a.get("name"):
                fun = self.store_get("fun", acc)
                a["tickets"] = fun.get("tickets") if isinstance(fun, dict) else None
                self.event("Nouveau compte sur FLIXORA : " + (acc_name or acc))
            a["phone"], a["last"] = name, time.time()
            a["name"] = acc_name or a.get("name") or "Compte " + acc[-4:]
            self.save_accounts()
        remote = ip.startswith("100.") and 64 <= int((ip.split(".") + ["0", "0"])[1] or 0) <= 127
        self.phones[name] = [time.time(), ip, remote]
        if len(self.phones) > 8:
            for k in sorted(self.phones, key=lambda k: self.phones[k][0])[:-8]:
                del self.phones[k]
        self.cfg["phones"] = self.phones
        save_config(self.cfg)

    def answer_pair(self, req, accept):
        if req in self.pairs and self.pairs[req].get("state") == "wait":
            self.pairs[req]["state"] = "ok" if accept else "no"
            self.event(("Relié : " if accept else "Refusé : ") + self.pairs[req]["name"])

    def event(self, text):
        line = time.strftime("%H:%M:%S  ") + text
        if self.on_event:
            self.on_event(line)
        else:
            print(line)

    def refresh_stats(self):
        if self.on_stats:
            self.on_stats(*self.library.stats())

    def start(self):
        if IS_WIN:
            try:   # le PC ne se met pas en veille tant que FLIXORA Server tourne (l'écran, lui, peut s'éteindre)
                import ctypes
                ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001)
            except Exception:
                pass
            if not self.cfg.get("autostart_v1"):   # une seule fois : démarrer avec Windows (désactivable dans Paramètres)
                try:
                    set_startup(True)
                    self.event("FLIXORA Server démarrera tout seul avec Windows (tu peux le couper dans Paramètres).")
                except Exception:
                    pass
                self.cfg["autostart_v1"] = True
                save_config(self.cfg)
        threading.Thread(target=game_watch_loop, args=(self.event,), daemon=True).start()
        self.httpd = FastServer(("0.0.0.0", PORT), Handler)
        self.httpd.daemon_threads = True
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        try:
            # porte Internet : seulement sur l'ordinateur lui-même (127.0.0.1), Tailscale Funnel la publie en https
            self.httpd_public = FastServer(("127.0.0.1", PUBLIC_PORT), PublicHandler)
            SHIELD.on_ban = lambda ip: self.event("Protection : une adresse qui envoyait trop de demandes est bloquée 15 minutes (%s)" % ip)
            self.httpd_public.daemon_threads = True
            threading.Thread(target=self.httpd_public.serve_forever, daemon=True).start()
        except OSError as e:
            self.event("Porte Internet indisponible : %s" % e)
        self._purge_old_keys()
        if self.cfg.get("funnel"):
            # Tailscale (si tu l'avais) reste allumé en secours : les téléphones déjà reliés gardent leur adresse
            def _fun():
                global PUBLIC_URL
                url, _ = funnel_start(self.event)
                if url:
                    if CF.get("url"):
                        PUBLIC_URL = CF["url"]           # Cloudflare passe devant quand il marche
                    self.event("✓ Accès par Internet (Tailscale, en secours) : %s" % url)
                    self.library.scan()
            threading.Thread(target=_fun, daemon=True).start()
        if self.cfg.get("cloud_tunnel", True):
            # accès Internet par Cloudflare, sans rien installer
            def _new_url(u):
                self.library.scan()
                try:
                    self.bot.push_soon()          # le bot connaît la nouvelle adresse tout de suite
                except Exception:
                    pass
            cf_start(self.event, _new_url)
        threading.Thread(target=self._discovery, daemon=True).start()
        threading.Thread(target=self.peers.loop, daemon=True).start()
        threading.Thread(target=self.dav.loop, daemon=True).start()
        threading.Thread(target=self.links.loop, daemon=True).start()
        threading.Thread(target=self.usb.loop, daemon=True).start()
        threading.Thread(target=self.intros.loop, daemon=True).start()
        threading.Thread(target=self.extraits.loop, daemon=True).start()
        threading.Thread(target=self.mail_dm_pending, daemon=True).start()
        threading.Thread(target=ensure_remote_firewall, args=(self.cfg, self.event), daemon=True).start()
        # à chaque démarrage, on réessaie les affiches qui n'avaient pas été trouvées
        self.library.online.forget_misses()
        if not self.cfg.get("restaure_originaux"):
            self.restore_originals()
        self.library.scan()
        self.upscaler = Upscaler(self)
        self.enhancer = Enhancer(self)
        NET["cfg"] = self.cfg
        self.light = LightMaker(self)
        threading.Thread(target=self._bot_setup_once, daemon=True).start()
        threading.Thread(target=net_measure_loop, args=(self,), daemon=True).start()
        if self.bot.token():
            self.bot.restart()
        self.refresh_stats()

    def restore_originals(self):
        """remet les films et séries exactement comme tu les avais mis (une seule fois) :
        les originaux rangés dans « FLIXORA originaux » reprennent leur place, les copies modifiées sont supprimées."""
        self.cfg["upscale"] = False
        self.cfg["restaure_originaux"] = True
        save_config(self.cfg)
        folder = os.path.abspath(self.cfg["folder"])
        odir = os.path.join(os.path.dirname(folder), "FLIXORA originaux")
        n = 0
        # fichiers temporaires d'une conversion interrompue
        for r, _d, fs in os.walk(folder):
            for f in fs:
                if f.endswith((".flixora-hq.tmp", ".flixora-1080p.tmp")):
                    try:
                        os.remove(os.path.join(r, f))
                    except OSError:
                        pass
        if os.path.isdir(odir):
            for r, _d, fs in os.walk(odir):
                for f in fs:
                    if not is_video(f):
                        continue
                    src = os.path.join(r, f)
                    rel = os.path.relpath(src, odir)
                    dest = os.path.join(folder, rel)
                    stem = os.path.splitext(dest)[0]
                    try:
                        os.makedirs(os.path.dirname(dest), exist_ok=True)
                        for cand in (stem + ".mp4", stem + " (HD).mp4", stem + " (1080p).mp4"):
                            if os.path.isfile(cand) and os.path.abspath(cand) != os.path.abspath(dest):
                                os.remove(cand)
                        if os.path.exists(dest):
                            os.remove(dest)
                        shutil.move(src, dest)
                        n += 1
                    except Exception as e:
                        self.event("Impossible de remettre %s (%s)" % (f, e))
            # on enlève les dossiers vides
            for r, ds, fs in sorted(os.walk(odir), key=lambda t: -len(t[0])):
                try:
                    if not os.listdir(r):
                        os.rmdir(r)
                except OSError:
                    pass
        cache = self.library.cache_dir
        for name in ("ameliorees.json", "hauteurs.json", "telephone.json"):
            try:
                os.remove(os.path.join(cache, name))
            except OSError:
                pass
        for d in ("telephone", "ia_travail"):
            shutil.rmtree(os.path.join(cache, d), ignore_errors=True)
        if n:
            self.event("✓ %d vidéo(s) remise(s) exactement comme tu les avais mises." % n)

    def _discovery(self):
        """répond au téléphone qui cherche le PC sur le Wi-Fi"""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind(("", DISCOVERY_PORT))
        except Exception as e:
            self.event("Recherche auto indisponible : %s" % e)
            return
        while True:
            try:
                data, addr = s.recvfrom(1024)
                if data.startswith(b"FLIXORA?"):
                    reply = json.dumps({"app": APP_NAME, "name": socket.gethostname(),
                                        "port": PORT}).encode("utf-8")
                    s.sendto(reply, addr)
            except Exception:
                time.sleep(0.5)


# ----------------------------------------------------------------- mises à jour
def verify_signature(data, sig):
    """vérifie une signature RSA (PKCS#1 v1.5, SHA-256) faite avec la clé secrète de math_0235"""
    import hmac
    n = int(PUB_N, 16)
    k = (n.bit_length() + 7) // 8
    if len(sig) != k:
        return False
    m = pow(int.from_bytes(sig, "big"), PUB_E, n).to_bytes(k, "big")
    info = bytes.fromhex("3031300d060960864801650304020105000420") + hashlib.sha256(data).digest()
    expected = b"\x00\x01" + b"\xff" * (k - 3 - len(info)) + b"\x00" + info
    return hmac.compare_digest(m, expected)


def check_update():
    """(numéro, url du programme, url de la signature) si une version plus récente existe.
    Le programme PC n'est plus sur la page publique des versions : il est dans la branche « pc-update »."""
    raw = "https://raw.githubusercontent.com/%s/pc-update/" % REPO
    try:
        build = int(OnlinePosters._get(raw + "build.txt?t=%d" % int(time.time()), 10).decode().strip())
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "flixora_version_cassee.txt")) as f:
                if int(f.read().strip() or 0) >= build:
                    return None      # cette version ne démarrait pas chez toi : on attend la suivante
        except (OSError, ValueError):
            pass
        if build > BUILD:
            return build, raw + "FLIXORA_PC.pyw?b=%d" % build, raw + "FLIXORA_PC.pyw.sig?b=%d" % build
        return None
    except Exception:
        pass
    data = json.loads(OnlinePosters._get("https://api.github.com/repos/%s/releases/latest" % REPO, 10))
    tag = data.get("tag_name", "")
    try:
        build = int(tag.rsplit(".", 1)[-1])
    except ValueError:
        return None
    if build <= BUILD:
        return None
    assets = {a.get("name"): a.get("browser_download_url") for a in data.get("assets", [])}
    if "FLIXORA_PC.pyw" in assets and "FLIXORA_PC.pyw.sig" in assets:
        return build, assets["FLIXORA_PC.pyw"], assets["FLIXORA_PC.pyw.sig"]
    return None


def apply_update(code_url, sig_url):
    """télécharge, vérifie la signature, remplace ce programme. Lève une erreur si quelque chose cloche."""
    code = OnlinePosters._get(code_url, 60)
    sig = OnlinePosters._get(sig_url, 30)
    if not verify_signature(code, sig):
        raise ValueError("signature invalide : mise à jour refusée")
    me = os.path.abspath(__file__)
    tmp = me + ".nouveau"
    with open(tmp, "wb") as f:
        f.write(code)
    try:
        shutil.copy2(me, me + ".ancien")
    except Exception:
        pass
    os.replace(tmp, me)


def restart_program():
    exe = sys.executable
    if IS_WIN and exe.lower().endswith("python.exe"):
        exe = exe[:-10] + "pythonw.exe"
    subprocess.Popen([exe, os.path.abspath(__file__), "--attendre"], creationflags=NO_WINDOW)


# ----------------------------------------------------------------- démarrage avec Windows
# ---------------------------------------------------------------- bonne piste audio
# Certains fichiers ont l'audiodescription (une voix qui décrit l'image) ou un commentaire en première piste.
# On choisit la piste normale, de préférence en français, sans jamais toucher au fichier d'origine.
AUDIO_BAD = re.compile(r"audio ?-?desc|\bAD\b|descri|malvoyant|mal-voyant|non ?-?voyant|visually|commentaire|commentary|r[ée]alisateur|director", re.I)
_AUD = {}
_AUD_BUSY = set()


def audio_pick(path):
    """numéro de la bonne piste audio (0 = la première)"""
    try:
        k = (path, os.path.getmtime(path))
    except Exception:
        return 0
    if k in _AUD:
        return _AUD[k]
    best = 0
    fp = find_tool("ffprobe")
    if fp:
        try:
            out = subprocess.run([fp, "-v", "error", "-select_streams", "a", "-show_entries",
                                  "stream=index,channels:stream_tags=language,title,handler_name:stream_disposition=default,visual_impaired,comment,hearing_impaired",
                                  "-of", "json", ff_source(path)], capture_output=True, text=True, timeout=40, creationflags=NO_WINDOW).stdout
            sts = json.loads(out or "{}").get("streams") or []
            scores = []
            for i, st in enumerate(sts):
                tg = st.get("tags") or {}
                dp = st.get("disposition") or {}
                label = " ".join(str(tg.get(x, "")) for x in ("title", "handler_name"))
                lang = str(tg.get("language", "")).lower()
                sc = 0.0
                if AUDIO_BAD.search(label) or dp.get("visual_impaired") or dp.get("comment"):
                    sc -= 10
                if lang in ("fre", "fra", "fr"):
                    sc += 3
                elif lang in ("", "und"):
                    sc += 1
                if dp.get("default"):
                    sc += 0.5
                sc -= i * 0.01
                scores.append(sc)
            if scores:
                best = max(range(len(scores)), key=lambda i: scores[i])
                if scores[best] - scores[0] < 1:      # la première piste va très bien : on n'y touche pas
                    best = 0
        except Exception:
            best = 0
    _AUD[k] = best
    return best


def audio_fixed(path, cache_dir, on_log=None):
    """copie (sans reconversion) avec la bonne piste audio en premier, gardée dans le cache ; None si pas besoin / pas prête"""
    ai = audio_pick(path)
    if not ai:
        return None
    ext = os.path.splitext(path)[1].lower() or ".mkv"
    try:
        st = os.stat(path)
    except Exception:
        return None
    d = os.path.join(cache_dir, "son")
    os.makedirs(d, exist_ok=True)
    out = os.path.join(d, hashlib.sha1(("%s|%s|%s" % (path, int(st.st_mtime), ai)).encode("utf-8")).hexdigest()[:16] + ext)
    if os.path.isfile(out):
        return out
    if out in _AUD_BUSY:
        return None
    _AUD_BUSY.add(out)

    def run():
        try:
            ff = find_tool("ffmpeg")
            fp = find_tool("ffprobe")
            n = 0
            try:
                o = subprocess.run([fp, "-v", "error", "-select_streams", "a", "-show_entries", "stream=index", "-of", "csv=p=0",
                                    ff_source(path)], capture_output=True, text=True, timeout=40, creationflags=NO_WINDOW).stdout
                n = len([x for x in (o or "").splitlines() if x.strip()])
            except Exception:
                pass
            maps = ["-map", "0:v:0", "-map", "0:a:%d" % ai] + sum([["-map", "0:a:%d" % i] for i in range(n) if i != ai], [])
            if ext == ".mkv":
                maps += ["-map", "0:s?"]
            tmp = out + ".part" + ext
            cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", ff_source(path)] + maps + [
                "-c", "copy", "-disposition:a", "0", "-disposition:a:0", "default", "-map_metadata", "0"]
            if ext in (".mp4", ".m4v", ".mov"):
                cmd += ["-movflags", "+faststart"]
            subprocess.run(cmd + [tmp], timeout=3 * 3600, creationflags=NO_WINDOW,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            if os.path.isfile(tmp) and os.path.getsize(tmp) > st.st_size * 0.5:
                os.replace(tmp, out)
                if on_log:
                    on_log("Bonne piste audio choisie (sans audiodescription) : %s" % os.path.basename(path))
            else:
                try:
                    os.remove(tmp)
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            _AUD_BUSY.discard(out)
    threading.Thread(target=run, daemon=True).start()
    return None


_THUMB_LOCK = threading.Lock()


def _thumb(src, w):
    """Copie allégée d'une affiche (largeur w, JPEG). Rien si Pillow n'est pas là."""
    try:
        from PIL import Image
    except Exception:
        return None
    try:
        st = os.stat(src)
        d = os.path.join(BASE, "flixora_vignettes")
        os.makedirs(d, exist_ok=True)
        key = "%s_%x_%d.jpg" % (hashlib.md5(src.encode("utf-8", "replace")).hexdigest()[:10], int(st.st_mtime), w)
        out = os.path.join(d, key)
        if os.path.isfile(out):
            return out
        with _THUMB_LOCK:
            if os.path.isfile(out):
                return out
            im = Image.open(src)
            im.draft("RGB", (w, w * 2))
            im = im.convert("RGB")
            if im.width > w:
                im = im.resize((w, int(im.height * w / im.width)), Image.LANCZOS)
            tmp = out + ".tmp"
            im.save(tmp, "JPEG", quality=82, optimize=True, progressive=True)
            os.replace(tmp, out)
        return out
    except Exception:
        return None


def startup_file():
    appdata = os.environ.get("APPDATA", "")
    return os.path.join(appdata, "Microsoft", "Windows", "Start Menu", "Programs",
                        "Startup", "FLIXORA_PC.bat")


def set_startup(enabled):
    path = startup_file()
    if not IS_WIN:
        return
    if enabled:
        pyw = sys.executable
        if pyw.lower().endswith("python.exe"):
            pyw = pyw[:-10] + "pythonw.exe"
        with open(path, "w", encoding="mbcs" if IS_WIN else "utf-8") as f:
            f.write('@echo off\r\nstart "" "%s" "%s"\r\n' % (pyw, os.path.abspath(__file__)))
    elif os.path.isfile(path):
        os.remove(path)


class Enhancer:
    """« Améliorer des vidéos » : tu choisis des vidéos et un dossier, FLIXORA PC crée une copie
    1080p (et 60 images/s) dans ce dossier. Tes fichiers d'origine ne sont jamais modifiés."""

    def __init__(self, server):
        self.server = server
        self.queue = []
        self.items = {}          # chemin -> {"state", "pct", "out"}
        self.running = False
        self.stop = False
        self.proc = None
        self.lock = threading.Lock()

    def add(self, paths, out_dir, hd=True, fps60=True, temp=False, label=None):
        with self.lock:
            for p in paths:
                if p not in self.items or self.items[p]["state"] in ("fini", "erreur", "annulé"):
                    self.items[p] = {"state": "en attente", "pct": 0, "out": "", "dir": out_dir, "hd": hd, "fps60": fps60,
                                     "temp": temp, "label": label}
                    self.queue.append(p)
            if not self.running:
                self.running = True
                self.stop = False
                threading.Thread(target=self._loop, daemon=True).start()

    def cancel(self):
        self.stop = True
        with self.lock:
            for p in self.queue:
                self.items[p]["state"] = "annulé"
            self.queue = []
        if self.proc:
            try:
                self.proc.kill()
            except Exception:
                pass

    def _loop(self):
        try:
            while not self.stop:
                with self.lock:
                    if not self.queue:
                        break
                    p = self.queue.pop(0)
                try:
                    self._one(p)
                finally:
                    if self.items.get(p, {}).get("temp"):
                        try:
                            os.remove(p)        # la copie envoyée depuis l'appli n'est plus utile
                        except OSError:
                            pass
        finally:
            self.running = False

    def _one(self, path):
        it = self.items[path]
        up = self.server.upscaler
        ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        if (not ffmpeg or not ffprobe) and up:
            it["state"] = "installation de ffmpeg…"
            up._auto_install()
            ffmpeg, ffprobe = find_tool("ffmpeg"), find_tool("ffprobe")
        if not ffmpeg or not ffprobe:
            it["state"] = "erreur"
            it["msg"] = "ffmpeg manquant : clique sur « Installer ffmpeg »"
            return
        if up:
            up._detect(ffmpeg)
        try:
            info = up.probe(ffprobe, path) if up else {}
        except Exception:
            it["state"] = "erreur"
            it["msg"] = "vidéo illisible"
            return
        h, fps, dur = info.get("h", 0), info.get("fps", 0), info.get("dur", 0)
        f = []
        if it["hd"] and h and h < 1040:
            f += up._prefilters(info, {"up": True}) if up else ["hqdn3d=1.4:1.2:5:5"]
        interp = it["fps60"] and 0 < fps < 47
        if interp:
            f.append("minterpolate=fps=60:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1:scd=fdiff:scd_threshold=8")
        if it["hd"] and h and h < 1040:
            f.append("scale=-2:1080:flags=lanczos+accurate_rnd+full_chroma_int")
            amt = 0.7 if h <= 480 else 0.55 if h <= 720 else 0.4
            f.append(("cas=%.2f" % amt) if (up and up.has_cas) else ("unsharp=5:5:%.2f:5:5:0.0" % (amt + 0.1)))
        hw = up.hw if up else ""
        copy_video = not f and info.get("codec") == "h264"
        f.append("format=nv12" if hw == "h264_qsv" else "format=yuv420p")
        stem = os.path.splitext(it.get("label") or os.path.basename(path))[0]
        tag = []
        if it["hd"]:
            tag.append("1080p" if h < 1040 else "%dp" % h)
        if interp or fps >= 47:
            tag.append("60 ips")
        out_dir = it["dir"]
        os.makedirs(out_dir, exist_ok=True)
        out = os.path.join(out_dir, "%s (%s).mp4" % (stem, " ".join(tag) or "MP4"))
        if os.path.abspath(out) == os.path.abspath(path):
            out = os.path.join(out_dir, "%s (FLIXORA).mp4" % stem)
        tmp = out + ".tmp"
        base = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", path, "-map", "0:v:0", "-map", "0:a?", "-vf", ",".join(f)]
        tail = ["-af", "aresample=async=1:first_pts=0,alimiter=limit=0.97:level=false", "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", "-progress", "pipe:1", "-nostats", "-f", "mp4", tmp]
        soft = ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-tune", "film", "-profile:v", "high"]
        tries = []
        if copy_video:
            cb = base[:base.index("-vf")]
            tries.append(cb + ["-c:v", "copy"] + tail)
        if hw:
            tries.append(base + up._hw_args(18) + tail)
        sbase = list(base)
        sbase[sbase.index("-vf") + 1] = sbase[sbase.index("-vf") + 1].replace("format=nv12", "format=yuv420p")
        tries.append(sbase + soft + tail)
        it["state"] = "en cours"
        self.server.event("Amélioration : %s → %s" % (os.path.basename(path), os.path.basename(out)))
        ok = False
        for cmd in tries:
            if self.stop:
                break
            try:
                self.proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, creationflags=NO_WINDOW)
                for line in self.proc.stdout:
                    if line.startswith("out_time_ms=") and dur > 0:
                        try:
                            it["pct"] = min(99, int(int(line.split("=")[1]) / 1e6 / dur * 100))
                        except ValueError:
                            pass
                ok = self.proc.wait() == 0 and os.path.isfile(tmp) and os.path.getsize(tmp) > 1024
            except Exception:
                ok = False
            self.proc = None
            if ok:
                break
        if ok and not self.stop:
            os.replace(tmp, out)
            it["state"], it["pct"], it["out"] = "fini", 100, out
            self.server.event("✓ Vidéo améliorée : %s" % out)
            try:
                self.server.library.scan()
                self.server.refresh_stats()
            except Exception:
                pass
        else:
            try:
                os.remove(tmp)
            except OSError:
                pass
            it["state"] = "annulé" if self.stop else "erreur"
            if not self.stop:
                it["msg"] = "conversion impossible"


# ----------------------------------------------------------------- interface
def run_gui():
    import tkinter as tk
    from tkinter import filedialog, messagebox, ttk

    # ------------------------------------------------------------------ thème
    BG, SIDE, PANEL, PANEL2, LINE = "#0e0e10", "#141416", "#1a1a1d", "#222226", "#2c2c31"
    RED, RED2, TXT, DIM, MUTED, OK, WARN, ERR = "#ffffff", "#d4d4d8", "#f2f2f3", "#a1a1aa", "#6b6b74", "#3ecf6e", "#f5a524", "#ff5d5d"
    F = "Segoe UI" if IS_WIN else "Inter"
    FS = "Segoe UI Semibold" if IS_WIN else "Inter Semi Bold"
    MONO = "Consolas" if IS_WIN else "DejaVu Sans Mono"

    root = tk.Tk()
    root.title("FLIXORA Server")
    root.configure(bg=BG)
    root.geometry("1080x700")
    root.minsize(900, 600)
    logo_path = os.path.join(BASE, "logo.png")
    icon = None
    try:
        if WEB_LOGO_B64:                    # le logo intégré au programme (toujours le plus récent)
            icon = tk.PhotoImage(data=WEB_LOGO_B64)
        elif os.path.isfile(logo_path):
            icon = tk.PhotoImage(file=logo_path)
        if icon:
            root.iconphoto(True, icon)
    except Exception:
        icon = None

    log_queue = queue.Queue()
    pair_queue = queue.Queue()
    update_queue = queue.Queue()
    restart_queue = queue.Queue()
    folder_queue = queue.Queue()
    n_films, n_series, n_eps, n_dev, n_anim = (tk.StringVar(value="—") for _ in range(5))

    def on_stats(f, s_, e, a=0):
        n_films.set(str(f)); n_series.set(str(s_)); n_eps.set(str(e)); n_anim.set(str(a))
        try:
            refresh_lib()
        except NameError:
            pass
    server = FlixoraServer(on_event=log_queue.put, on_stats=lambda *a: root.after(0, on_stats, *a))
    server.on_pair = lambda req, name, ip: pair_queue.put((req, name, ip))
    server.on_pick_folder = lambda: folder_queue.put(1)

    def ago(t):
        s = int(time.time() - (t or 0))
        return "à l'instant" if s < 60 else "il y a %d min" % (s // 60) if s < 3600 else \
            "il y a %d h" % (s // 3600) if s < 86400 else "il y a %d j" % (s // 86400)

    # ------------------------------------------------------------------ composants
    def button(parent, text, cmd, kind="secondary", side="left", padx=(0, 8)):
        colors = {"primary": (RED, RED2, "black"), "secondary": (PANEL2, "#2f2f35", TXT),
                  "danger": (PANEL2, "#3a1517", ERR), "ghost": (PANEL, PANEL2, DIM)}[kind]
        b = tk.Label(parent, text=text, bg=colors[0], fg=colors[2], font=(FS, 10), padx=16, pady=7, cursor="hand2")
        b.bind("<Enter>", lambda e: b.config(bg=colors[1]))
        b.bind("<Leave>", lambda e: b.config(bg=colors[0]))
        b.bind("<Button-1>", lambda e: cmd())
        if side:
            b.pack(side=side, padx=padx)
        return b

    def section(parent, title, subtitle=None):
        f = tk.Frame(parent, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        f.pack(fill="x", pady=(0, 14))
        tk.Label(f, text=title, fg=TXT, bg=PANEL, font=(FS, 11)).pack(anchor="w", padx=18, pady=(14, 0))
        if subtitle:
            tk.Label(f, text=subtitle, fg=DIM, bg=PANEL, font=(F, 9), justify="left", wraplength=700).pack(anchor="w", padx=18, pady=(2, 0))
        body = tk.Frame(f, bg=PANEL)
        body.pack(fill="x", padx=18, pady=(10, 16))
        return body

    def kv(parent, key, var=None, text=None, color=TXT, mono=False):
        r = tk.Frame(parent, bg=PANEL)
        r.pack(fill="x", pady=3)
        tk.Label(r, text=key, fg=DIM, bg=PANEL, font=(F, 10), width=22, anchor="w").pack(side="left")
        l = tk.Label(r, textvariable=var, text=text, fg=color, bg=PANEL, font=(MONO if mono else F, 10), anchor="w", justify="left", wraplength=560)
        l.pack(side="left", fill="x")
        return l

    # ------------------------------------------------------------------ structure
    side = tk.Frame(root, bg=SIDE, width=228)
    side.pack(side="left", fill="y")
    side.pack_propagate(False)
    tk.Frame(root, bg=LINE, width=1).pack(side="left", fill="y")
    main = tk.Frame(root, bg=BG)
    main.pack(side="left", fill="both", expand=True)

    brand = tk.Frame(side, bg=SIDE)
    brand.pack(fill="x", padx=20, pady=(22, 26))
    small_logo = None
    if WEB_LOGO_B64 or os.path.isfile(logo_path):
        try:
            small_logo = tk.PhotoImage(data=WEB_LOGO_B64).subsample(24, 24) if WEB_LOGO_B64 else tk.PhotoImage(file=logo_path).subsample(12, 12)
            tk.Label(brand, image=small_logo, bg=SIDE).pack(side="left", padx=(0, 10))
        except Exception:
            pass
    bt = tk.Frame(brand, bg=SIDE)
    bt.pack(side="left")
    tk.Label(bt, text="FLIXORA", fg=RED, bg=SIDE, font=(F + (" Black" if IS_WIN else ""), 15, "bold")).pack(anchor="w")
    tk.Label(bt, text="Serveur multimédia", fg=MUTED, bg=SIDE, font=(F, 9)).pack(anchor="w")

    nav = tk.Frame(side, bg=SIDE)
    nav.pack(fill="x")
    foot = tk.Frame(side, bg=SIDE)
    foot.pack(side="bottom", fill="x", padx=20, pady=18)
    status_lbl = tk.Label(foot, text="●  Serveur actif", fg=OK, bg=SIDE, font=(FS, 9), anchor="w")
    status_lbl.pack(fill="x")
    tk.Label(foot, text="Port %d  ·  Version 1.0.%s" % (PORT, BUILD), fg=MUTED, bg=SIDE, font=(F, 8), anchor="w").pack(fill="x", pady=(3, 0))

    # bandeau de mise à jour (en haut du contenu)
    upd_frame = tk.Frame(main, bg="#24110f", highlightbackground="#5a1c1a", highlightthickness=1)
    upd_var = tk.StringVar()
    tk.Label(upd_frame, textvariable=upd_var, fg=TXT, bg="#24110f", font=(F, 10)).pack(side="left", padx=16, pady=9)
    head_anchor = tk.Frame(main, bg=BG, height=1)
    head_anchor.pack(fill="x")

    pages, nav_items = {}, {}
    current = {"p": None}

    def page(key, label, title, subtitle):
        outer = tk.Frame(main, bg=BG)
        canvas = tk.Canvas(outer, bg=BG, highlightthickness=0, bd=0)
        sb = tk.Scrollbar(outer, orient="vertical", command=canvas.yview, width=10, bg=BG, troughcolor=BG, bd=0, relief="flat")
        inner = tk.Frame(canvas, bg=BG)
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        outer._canvas = canvas
        hdr = tk.Frame(inner, bg=BG)
        hdr.pack(fill="x", padx=34, pady=(28, 18))
        tk.Label(hdr, text=title, fg=TXT, bg=BG, font=(FS, 20)).pack(anchor="w")
        tk.Label(hdr, text=subtitle, fg=DIM, bg=BG, font=(F, 10)).pack(anchor="w", pady=(4, 0))
        body = tk.Frame(inner, bg=BG)
        body.pack(fill="both", expand=True, padx=34, pady=(0, 24))
        pages[key] = outer

        item = tk.Frame(nav, bg=SIDE, cursor="hand2")
        item.pack(fill="x", pady=1)
        bar = tk.Frame(item, bg=SIDE, width=3)
        bar.pack(side="left", fill="y")
        lab = tk.Label(item, text=label, fg=DIM, bg=SIDE, font=(F, 10), anchor="w", padx=17, pady=9)
        lab.pack(side="left", fill="x", expand=True)
        nav_items[key] = (item, bar, lab)
        for w in (item, lab):
            w.bind("<Button-1>", lambda e, k=key: show(k))
            w.bind("<Enter>", lambda e, k=key: current["p"] != k and (item.config(bg=PANEL), lab.config(bg=PANEL)))
            w.bind("<Leave>", lambda e, k=key: current["p"] != k and (item.config(bg=SIDE), lab.config(bg=SIDE)))
        return body

    def show(key):
        if current["p"]:
            pages[current["p"]].pack_forget()
            it, bar, lab = nav_items[current["p"]]
            it.config(bg=SIDE); bar.config(bg=SIDE); lab.config(bg=SIDE, fg=DIM, font=(F, 10))
        current["p"] = key
        pages[key].pack(fill="both", expand=True)
        it, bar, lab = nav_items[key]
        it.config(bg=PANEL); bar.config(bg=RED); lab.config(bg=PANEL, fg=TXT, font=(FS, 10))

    def on_wheel(e):
        p = current["p"]
        if p:
            pages[p]._canvas.yview_scroll(int(-e.delta / 120) if e.delta else (-1 if e.num == 4 else 1), "units")
    root.bind_all("<MouseWheel>", on_wheel)
    root.bind_all("<Button-4>", on_wheel)
    root.bind_all("<Button-5>", on_wheel)

    # ================================================================== Vue d'ensemble
    p = page("home", "Vue d'ensemble", "Vue d'ensemble", "État du serveur et de ta bibliothèque.")
    tiles = tk.Frame(p, bg=BG)
    tiles.pack(fill="x", pady=(0, 14))
    for i, (var, lab) in enumerate(((n_films, "Films"), (n_series, "Séries"), (n_anim, "Animés"), (n_eps, "Épisodes"), (n_dev, "Appareils reliés"))):
        t = tk.Frame(tiles, bg=PANEL, highlightbackground=LINE, highlightthickness=1)
        t.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
        tiles.grid_columnconfigure(i, weight=1, uniform="t")
        tk.Label(t, text=lab, fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w", padx=16, pady=(14, 0))
        tk.Label(t, textvariable=var, fg=TXT, bg=PANEL, font=(FS, 24)).pack(anchor="w", padx=16, pady=(0, 14))

    def fmt_size(b):
        b = float(b or 0)
        for u in ("o", "Ko", "Mo", "Go", "To"):
            if b < 1024 or u == "To":
                return ("%.0f %s" if u in ("o", "Ko") else "%.1f %s") % (b, u)
            b /= 1024

    def fmt_dur(sec):
        sec = int(sec)
        d, h, m = sec // 86400, sec % 86400 // 3600, sec % 3600 // 60
        return ("%d j " % d if d else "") + ("%d h " % h if d or h else "") + "%d min" % m

    # lectures en cours
    live_sec = section(p, "Lectures en cours")
    live_box = tk.Frame(live_sec, bg=PANEL)
    live_box.pack(fill="x")

    # débit
    net_sec = section(p, "Débit sortant")
    net_top = tk.Frame(net_sec, bg=PANEL)
    net_top.pack(fill="x")
    rate_var, peak_var, total_var = tk.StringVar(value="0 Mb/s"), tk.StringVar(value="—"), tk.StringVar(value="0 o")
    for var, lab in ((rate_var, "Maintenant"), (peak_var, "Pic (2 min)"), (total_var, "Envoyé depuis le démarrage")):
        c_ = tk.Frame(net_top, bg=PANEL)
        c_.pack(side="left", padx=(0, 44))
        tk.Label(c_, text=lab, fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")
        tk.Label(c_, textvariable=var, fg=TXT, bg=PANEL, font=(FS, 15)).pack(anchor="w")
    graph = tk.Canvas(net_sec, bg=PANEL, height=120, highlightthickness=0, bd=0)
    graph.pack(fill="x", pady=(12, 0))
    rates = [0.0] * 60
    net_state = {"tx": server.tx_bytes, "t": time.time()}

    def draw_graph():
        graph.delete("all")
        w, h = max(graph.winfo_width(), 200), 120
        top = max(max(rates), 1.0)
        for i in range(4):
            y = 8 + (h - 24) * i / 3
            graph.create_line(0, y, w, y, fill=LINE)
            if i < 3:
                graph.create_text(w - 4, y + 2, text="%.0f Mb/s" % (top * (3 - i) / 3), fill=MUTED, font=(F, 7), anchor="ne")
        pts = []
        for i, r in enumerate(rates):
            pts += [i * w / (len(rates) - 1), 8 + (h - 24) * (1 - r / top)]
        base = 8 + (h - 24)
        graph.create_polygon([0, base] + pts + [w, base], fill="#3a0d10", outline="")
        graph.create_line(pts, fill=RED, width=2, smooth=True)
        graph.create_text(2, h - 2, text="il y a 2 min", fill=MUTED, font=(F, 7), anchor="sw")
        graph.create_text(w - 2, h - 2, text="maintenant", fill=MUTED, font=(F, 7), anchor="se")

    # serveur
    st = section(p, "Serveur")
    lan_var, ts_var, folder_var, dev_var = tk.StringVar(), tk.StringVar(), tk.StringVar(value=server.cfg["folder"]), tk.StringVar()
    up_var, disk_var = tk.StringVar(), tk.StringVar()
    kv(st, "En ligne depuis", up_var)
    kv(st, "Réseau local", lan_var, mono=True)
    ts_lbl = kv(st, "Accès à distance", ts_var)
    dev_lbl = kv(st, "Dernier appareil vu", dev_var)
    kv(st, "Dossier", folder_var)
    kv(st, "Stockage", disk_var)
    disk_bar = tk.Canvas(st, bg=PANEL2, height=6, highlightthickness=0, bd=0)
    disk_bar.pack(fill="x", pady=(6, 0))

    def refresh_disk():
        try:
            du = shutil.disk_usage(server.cfg["folder"])
            disk_var.set("%s libres sur %s" % (fmt_size(du.free), fmt_size(du.total)))
            disk_bar.delete("all")
            w = max(disk_bar.winfo_width(), 100)
            used = (du.total - du.free) / max(du.total, 1)
            disk_bar.create_rectangle(0, 0, w * used, 6, fill=WARN if used > .9 else RED, outline="")
        except Exception:
            disk_var.set("—")

    def refresh_live():
        for w in live_box.winfo_children():
            w.destroy()
        streams = server.active_streams()
        if not streams:
            tk.Label(live_box, text="Rien en lecture pour le moment.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for i, v in enumerate(streams):
            if i:
                tk.Frame(live_box, bg=LINE, height=1).pack(fill="x", pady=6)
            r = tk.Frame(live_box, bg=PANEL)
            r.pack(fill="x")
            tk.Label(r, text="▶", fg=RED, bg=PANEL, font=(F, 11)).pack(side="left", padx=(0, 10))
            info = tk.Frame(r, bg=PANEL)
            info.pack(side="left")
            tk.Label(info, text=server.video_title(v["vid"]), fg=TXT, bg=PANEL, font=(FS, 10)).pack(anchor="w")
            remote = v["ip"].startswith("100.")
            tk.Label(info, text="%s  ·  %s  ·  depuis %s" % (v["who"], "À distance" if remote else "Réseau local", fmt_dur(time.time() - v["since"])),
                     fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")
            tk.Label(r, text=fmt_size(v["bytes"]), fg=DIM, bg=PANEL, font=(F, 9)).pack(side="right")

    recent = section(p, "Activité récente")
    mini_log = tk.Text(recent, bg=PANEL, fg=DIM, relief="flat", font=(MONO, 9), height=8, bd=0, state="disabled", wrap="none", highlightthickness=0)
    mini_log.pack(fill="x")

    # ================================================================== Bibliothèque
    p = page("lib", "Bibliothèque", "Bibliothèque", "Le dossier où tu ranges tes films, séries et vidéos.")
    b = section(p, "Dossier", "Chaque film dans le dossier, chaque série dans un sous-dossier. "
                             "FLIXORA récupère les affiches et les infos automatiquement.")
    tk.Label(b, textvariable=folder_var, fg=TXT, bg=PANEL2, font=(MONO, 10), anchor="w", padx=12, pady=9).pack(fill="x", pady=(0, 12))
    row = tk.Frame(b, bg=PANEL)
    row.pack(fill="x")

    def open_folder():
        pth = server.cfg["folder"]
        prepare_folder(pth)
        if IS_WIN:
            os.startfile(pth)
        else:
            subprocess.Popen(["xdg-open", pth])

    def change_folder():
        pth = filedialog.askdirectory(initialdir=server.cfg["folder"], title="Choisir le dossier de la bibliothèque")
        if pth:
            server.cfg["folder"] = os.path.normpath(pth)
            save_config(server.cfg)
            folder_var.set(server.cfg["folder"])
            server.library.scan()
            server.refresh_stats()
            server.event("Nouveau dossier : " + server.cfg["folder"])

    def rescan():
        server.library.online.forget_misses()
        server.library.scan()
        server.refresh_stats()
        server.event("Bibliothèque analysée à nouveau")
    button(row, "Ouvrir le dossier", open_folder, "primary")
    button(row, "Changer de dossier", change_folder)
    button(row, "Analyser à nouveau", rescan)

    b = section(p, "Titres", "Tout ce que FLIXORA a trouvé dans ton dossier.")
    srow = tk.Frame(b, bg=PANEL)
    srow.pack(fill="x", pady=(0, 10))
    q_var = tk.StringVar()
    tk.Entry(srow, textvariable=q_var, bg=PANEL2, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0,
             font=(F, 10)).pack(side="left", fill="x", expand=True, ipady=7, ipadx=8)
    lib_count = tk.Label(srow, text="", fg=DIM, bg=PANEL, font=(F, 9))
    lib_count.pack(side="right", padx=(12, 0))
    sty = ttk.Style()
    try:
        sty.theme_use("clam")
    except Exception:
        pass
    sty.configure("Fx.Treeview", background=PANEL, fieldbackground=PANEL, foreground=TXT, rowheight=30, borderwidth=0, font=(F, 10),
                  bordercolor=LINE, lightcolor=PANEL, darkcolor=PANEL)
    sty.layout("Fx.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    sty.configure("Fx.Treeview.Heading", background=PANEL2, foreground=DIM, relief="flat", font=(FS, 9), padding=(8, 6))
    sty.map("Fx.Treeview", background=[("selected", "#3a0d10")], foreground=[("selected", TXT)])
    sty.map("Fx.Treeview.Heading", background=[("active", LINE)])
    cols = ("type", "year", "detail", "size", "added")
    tree = ttk.Treeview(b, columns=cols, show="tree headings", style="Fx.Treeview", height=14)
    tree.heading("#0", text="Titre", anchor="w")
    for c_, t_, w_ in (("type", "Type", 90), ("year", "Année", 70), ("detail", "Contenu", 130), ("size", "Taille", 90), ("added", "Ajouté", 110)):
        tree.heading(c_, text=t_, anchor="w")
        tree.column(c_, width=w_, anchor="w", stretch=False)
    tree.column("#0", width=300, stretch=True)
    tree.pack(fill="x")
    lib_sort = {"col": "#0", "rev": False}

    def lib_rows():
        out = []
        for it in (server.library.catalog or {}).get("items", []):
            if it.get("type") == "serie":
                eps = [e for se in it.get("seasons") or [] for e in se.get("episodes") or []]
                ns = len(it.get("seasons") or [])
                detail = "%d saison%s · %d ép." % (ns, "s" if ns > 1 else "", len(eps))
                size = sum(e.get("size") or 0 for e in eps)
                kind = "Série"
            else:
                m = it.get("minutes") or 0
                detail = ("%d h %02d" % (m // 60, m % 60)) if m else ""
                size = it.get("size") or 0
                kind = {"video": "Vidéo", "music": "Musique"}.get(it.get("kind"), "Film")
            out.append((it.get("title", "?"), kind, str(it.get("year") or ""), detail, size,
                        it.get("added") or 0))
        return out

    def refresh_lib(*_):
        q = q_var.get().strip().lower()
        rows = [r for r in lib_rows() if not q or q in r[0].lower()]
        idx = {"#0": 0, "type": 1, "year": 2, "detail": 3, "size": 4, "added": 5}[lib_sort["col"]]
        rows.sort(key=lambda r: (r[idx].lower() if isinstance(r[idx], str) else r[idx]), reverse=lib_sort["rev"])
        tree.delete(*tree.get_children())
        for r in rows:
            tree.insert("", "end", text="  " + r[0], values=(r[1], r[2], r[3], fmt_size(r[4]) if r[4] else "",
                                                       time.strftime("%d/%m/%Y", time.localtime(r[5])) if r[5] else ""))
        tot = sum(r[4] for r in lib_rows())
        lib_count.config(text="%d titre%s  ·  %s" % (len(rows), "s" if len(rows) > 1 else "", fmt_size(tot)))

    def sort_by(c_):
        lib_sort["rev"] = not lib_sort["rev"] if lib_sort["col"] == c_ else c_ in ("size", "added")
        lib_sort["col"] = c_
        refresh_lib()
    tree.heading("#0", command=lambda: sort_by("#0"))
    for c_ in cols:
        tree.heading(c_, command=lambda c_=c_: sort_by(c_))
    q_var.trace_add("write", refresh_lib)

    # ================================================================== Appareils
    p = page("dev", "Appareils", "Appareils", "Les téléphones et PC reliés à ce serveur.")
    b = section(p, "Relier un téléphone",
                "Sur le téléphone, connecté au même Wi-Fi : FLIXORA → Relier. Une demande s'affiche ici, il suffit de l'accepter. "
                "Chaque appareil reçoit sa propre clé : il reste connecté, même si le code ci-dessous change.")
    code_row = tk.Frame(b, bg=PANEL)
    code_row.pack(fill="x", pady=(0, 12))
    tk.Label(code_row, text="Adresse", fg=DIM, bg=PANEL, font=(F, 9)).grid(row=0, column=0, sticky="w")
    tk.Label(code_row, text="Code de liaison", fg=DIM, bg=PANEL, font=(F, 9)).grid(row=0, column=1, sticky="w", padx=(40, 0))
    tk.Label(code_row, text="%s:%d" % (local_ip(), PORT), fg=TXT, bg=PANEL, font=(MONO, 14)).grid(row=1, column=0, sticky="w")
    code_lbl = tk.Label(code_row, text=server.cfg["code"], fg=TXT, bg=PANEL, font=(MONO, 14, "bold"))
    code_lbl.grid(row=1, column=1, sticky="w", padx=(40, 0))
    row = tk.Frame(b, bg=PANEL)
    row.pack(fill="x")

    def new_code():
        server.cfg["code"] = "%04d" % random.randint(0, 9999)
        save_config(server.cfg)
        code_lbl.config(text=server.cfg["code"])
        server.event("Nouveau code de liaison. Les appareils déjà reliés restent connectés.")

    def kick_all():
        if not messagebox.askyesno("FLIXORA Server", "Déconnecter tous les appareils (reliés et invités) ?\n"
                                   "Chacun devra être relié ou invité à nouveau.", icon="warning"):
            return
        server.cfg["code"] = "%04d" % random.randint(0, 9999)
        server.cfg["keys"] = {}
        save_config(server.cfg)
        code_lbl.config(text=server.cfg["code"])
        server.event("Tous les appareils ont été déconnectés.")
    button(row, "Nouveau code", new_code)
    button(row, "Déconnecter tous les appareils", kick_all, "danger")

    b = section(p, "Appareils récents")
    dev_box = tk.Frame(b, bg=PANEL)
    dev_box.pack(fill="x")

    def refresh_devices():
        for w in dev_box.winfo_children():
            w.destroy()
        ph = sorted(list(server.phones.items()), key=lambda kv_: -kv_[1][0])
        n_dev.set(str(len(ph)))
        if not ph:
            tk.Label(dev_box, text="Aucun appareil pour l'instant.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for name, v in ph:
            r = tk.Frame(dev_box, bg=PANEL)
            r.pack(fill="x", pady=4)
            fresh = time.time() - v[0] < 900
            tk.Label(r, text="●", fg=OK if fresh else MUTED, bg=PANEL, font=(F, 9)).pack(side="left")
            tk.Label(r, text=name, fg=TXT, bg=PANEL, font=(FS, 10)).pack(side="left", padx=(8, 0))
            tk.Label(r, text=("À distance" if len(v) > 2 and v[2] else "Réseau local") + "  ·  " + ago(v[0]),
                     fg=DIM, bg=PANEL, font=(F, 9)).pack(side="right")

    # ================================================================== Accès à distance
    p = page("remote", "Accès à distance", "Accès à distance", "Regarder hors de chez toi grâce à Tailscale, sans ouvrir de port.")
    b = section(p, "Tailscale")
    remote_lbl = tk.Label(b, text="", fg=TXT, bg=PANEL, font=(F, 10), justify="left", wraplength=680, anchor="w")
    remote_lbl.pack(fill="x", pady=(0, 12))
    rb = tk.Frame(b, bg=PANEL)
    rb.pack(fill="x")

    def refresh_remote():
        ts = tailscale_ip()
        if CF.get("url"):
            remote_lbl.config(text="Actif par Cloudflare  ·  %s\nTes amis regardent depuis n'importe où (4G, 5G, autre Wi-Fi) en se connectant avec Discord. Rien à installer." % CF["url"], fg=OK)
            ts_var.set("Actif (Cloudflare)")
            ts_lbl.config(fg=OK)
        elif ts:
            remote_lbl.config(text="Connecté  ·  %s:%d\nLes appareils autorisés peuvent regarder depuis n'importe quel réseau tant que ce PC est allumé." % (ts, PORT), fg=OK)
            ts_var.set("Actif (Tailscale %s)" % ts)
            ts_lbl.config(fg=OK)
        else:
            remote_lbl.config(text="Non connecté. Installe Tailscale et connecte-toi avec le même compte sur ce PC et sur le téléphone.", fg=WARN)
            ts_var.set("Inactif")
            ts_lbl.config(fg=WARN)

    def auto_tailscale():
        if IS_WIN and not tailscale_installed() and not server.cfg.get("ts_auto_done"):
            server.cfg["ts_auto_done"] = True
            save_config(server.cfg)

            def run():
                install_tailscale(lambda m: log_queue.put(time.strftime("%H:%M:%S  ") + m))
                root.after(0, refresh_remote)
            threading.Thread(target=run, daemon=True).start()
    root.after(4000, auto_tailscale)
    button(rb, "Installer Tailscale", lambda: threading.Thread(target=lambda: (install_tailscale(
        lambda m: log_queue.put(time.strftime("%H:%M:%S  ") + m)), root.after(0, refresh_remote)), daemon=True).start())
    button(rb, "Console Tailscale", lambda: __import__("webbrowser").open("https://login.tailscale.com/admin/machines"))
    button(rb, "Actualiser", refresh_remote)

    def invite_code(who="Invité"):
        root.after(300, refresh_guests)
        return server.invite_code(who)

    def open_invite():
        w = tk.Toplevel(root)
        w.title("Inviter un appareil")
        w.configure(bg=PANEL)
        w.geometry("600x500")
        w.transient(root)
        tk.Label(w, text="Inviter un appareil distant", fg=TXT, bg=PANEL, font=(FS, 15)).pack(anchor="w", padx=24, pady=(22, 4))
        if not tailscale_ip():
            tk.Label(w, text="Tailscale n'est pas connecté sur ce PC. Connecte-le avant d'envoyer l'invitation.",
                     fg=WARN, bg=PANEL, font=(F, 10), wraplength=550, justify="left").pack(anchor="w", padx=24, pady=(4, 0))
        steps = tk.Frame(w, bg=PANEL)
        steps.pack(fill="x", padx=24, pady=10)
        steps_list = (("Envoie-lui le code d'invitation ci-dessous (accès par Internet actif : rien d'autre à installer).",)
                      if PUBLIC_URL else
                      ("La personne installe Tailscale sur son téléphone et crée un compte.",
                       "Dans la console Tailscale, partage ce PC avec elle (Share). Elle ne voit que ce PC.",
                       "Envoie-lui le code d'invitation ci-dessous.  (Plus simple : active « Accès par Internet ».)"))
        for i, s_ in enumerate(steps_list + (
                                "Téléphone : FLIXORA → « J'ai un code d'invitation » → coller.  Autre appareil : FLIXORA Web → Se connecter avec Discord.",)):
            r = tk.Frame(steps, bg=PANEL)
            r.pack(fill="x", pady=3)
            tk.Label(r, text=str(i + 1), fg="black", bg=RED, font=(FS, 9), width=2).pack(side="left", anchor="n")
            tk.Label(r, text=s_, fg=TXT, bg=PANEL, font=(F, 10), wraplength=500, justify="left").pack(side="left", padx=10)
        tk.Label(w, text="L'accès est permanent. Tu peux le retirer à tout moment dans « Téléphones invités ».",
                 fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w", padx=24)
        nrow = tk.Frame(w, bg=PANEL)
        nrow.pack(fill="x", padx=24, pady=(12, 0))
        tk.Label(nrow, text="Nom de la personne", fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")
        name_var = tk.StringVar()
        ne = tk.Entry(nrow, textvariable=name_var, bg=BG, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0, font=(F, 11))
        ne.pack(fill="x", ipady=7, ipadx=8, pady=(4, 0))
        ne.focus_set()
        box = tk.Text(w, height=4, wrap="char", bg=BG, fg=MUTED, relief="flat", font=(MONO, 10), padx=10, pady=8)
        box.insert("1.0", "Le code apparaîtra ici.")
        box.configure(state="disabled")
        box.pack(fill="x", padx=24, pady=(12, 10))
        made = {}

        def copy():
            if "code" not in made:
                made["code"] = invite_code(name_var.get().strip() or "Invité")
                ne.configure(state="disabled")
                box.configure(state="normal", fg=TXT)
                box.delete("1.0", "end")
                box.insert("1.0", made["code"])
                box.configure(state="disabled")
                server.event("✓ Invitation créée pour %s" % (name_var.get().strip() or "Invité"))
            root.clipboard_clear()
            root.clipboard_append(made["code"])
            cb.config(text="Copié")
        crow = tk.Frame(w, bg=PANEL)
        crow.pack(anchor="w", padx=24, pady=4)
        cb = button(crow, "Créer et copier le code", copy, "primary")
        button(crow, "Partager ce PC dans Tailscale", lambda: __import__("webbrowser").open("https://login.tailscale.com/admin/machines"))
        button(crow, "Lien FLIXORA Web", lambda: (root.clipboard_clear(), root.clipboard_append(
            "https://flixora-bot-discord.vercel.app/"), server.event("✓ Lien de FLIXORA Web copié")))
        button(crow, "Fermer", w.destroy, "ghost")

    # ---- accès par Internet (Tailscale Funnel) : tes invités n'ont rien à installer à part FLIXORA
    b = section(p, "Accès par Internet (recommandé pour les invités)",
                "Donne à ton serveur une adresse https fixe. Tes invités (Couvin, Chimay, n'importe où) regardent sans installer Tailscale. "
                "Seules les clés d'invitation marchent par cette porte : pas le code à 4 chiffres, pas « Relier ».")
    fun_lbl = tk.Label(b, text="", fg=TXT, bg=PANEL, font=(F, 10), justify="left", wraplength=680, anchor="w")
    fun_lbl.pack(fill="x", pady=(0, 12))
    frow = tk.Frame(b, bg=PANEL)
    frow.pack(fill="x")

    def refresh_funnel():
        if PUBLIC_URL:
            fun_lbl.config(text="Actif  ·  %s\nLes nouvelles invitations contiennent cette adresse. Les téléphones déjà reliés l'apprennent tout seuls." % PUBLIC_URL, fg=OK)
            fun_btn.config(text="Désactiver")
        else:
            fun_lbl.config(text="Désactivé." if tailscale_installed() or not IS_WIN else "Installe d'abord Tailscale sur ce PC (section ci-dessus).", fg=DIM)
            fun_btn.config(text="Activer l'accès par Internet")

    def toggle_funnel():
        if PUBLIC_URL:
            if not messagebox.askyesno("FLIXORA Server", "Couper l'accès par Internet ?\nLes invités devront passer par Tailscale."):
                return
            funnel_stop()
            server.cfg["funnel"] = False
            save_config(server.cfg)
            server.event("Accès par Internet coupé")
            refresh_funnel()
            return
        fun_lbl.config(text="Activation…", fg=DIM)

        def run():
            url, link = funnel_start(lambda m: log_queue.put(time.strftime("%H:%M:%S  ") + m))

            def done():
                if url:
                    server.cfg["funnel"] = True
                    save_config(server.cfg)
                    server.library.scan()
                    server.event("✓ Accès par Internet actif : " + url)
                elif link:
                    __import__("webbrowser").open(link)
                    messagebox.showinfo("FLIXORA Server", "Une page Tailscale vient de s'ouvrir.\n\n"
                                        "Clique sur le bouton pour autoriser Funnel (une seule fois), puis reviens ici "
                                        "et clique encore sur « Activer l'accès par Internet ».")
                else:
                    messagebox.showerror("FLIXORA Server", "Impossible d'activer l'accès par Internet.\n"
                                         "Vérifie que Tailscale est installé et connecté sur ce PC (le Journal donne le détail).")
                refresh_funnel()
            root.after(0, done)
        threading.Thread(target=run, daemon=True).start()
    fun_btn = button(frow, "Activer l'accès par Internet", toggle_funnel, "primary")
    refresh_funnel()

    b = section(p, "Inviter quelqu'un", "Plus d'invitations ni de clés : la personne rejoint ton serveur Discord, tu l'acceptes, "
                "puis elle se connecte avec Discord dans le .exe, l'APK ou FLIXORA Web.")
    refresh_remote()

    def _remote_loop():                      # l'adresse Cloudflare arrive quelques secondes après le démarrage
        try:
            refresh_remote()
        except Exception:
            pass
        root.after(15000, _remote_loop)
    root.after(8000, _remote_loop)

    # ---------------------------------------------------------- ta connexion
    b = section(p, "Ta connexion", "Ceux qui regardent de loin (4G, 5G, autre Wi-Fi) passent par l'envoi de ta box. "
                "FLIXORA n'en prend qu'une partie, partagée entre eux : il t'en reste toujours. Sur ton Wi-Fi, rien n'est freiné.")
    net_lbl = tk.Label(b, text="", fg=TXT, bg=PANEL, font=(F, 10), justify="left", anchor="w", wraplength=680)
    net_lbl.pack(fill="x", pady=(0, 10))
    mode_var = tk.StringVar(value={0: "auto", -1: "off"}.get(server.cfg.get("net_cap", 0), "manu"))
    manu_var = tk.StringVar(value=str(server.cfg.get("net_cap")) if server.cfg.get("net_cap", 0) > 0 else "20")
    share_var = tk.IntVar(value=int(server.cfg.get("net_share", 70)))

    def net_apply(*_):
        m = mode_var.get()
        if m == "auto":
            server.cfg["net_cap"] = 0
        elif m == "off":
            server.cfg["net_cap"] = -1
        else:
            try:
                server.cfg["net_cap"] = max(2, int(float(manu_var.get().replace(",", "."))))
            except ValueError:
                server.cfg["net_cap"] = 20
        server.cfg["net_share"] = int(share_var.get())
        save_config(server.cfg)
        refresh_net()
    for val, txt in (("auto", "Automatique : une part de ma vitesse d'envoi (mesurée toute seule)"),
                     ("manu", "Je choisis le maximum en Mb/s"), ("off", "Aucune limite (pas conseillé)")):
        tk.Radiobutton(b, text=txt, value=val, variable=mode_var, command=net_apply, bg=PANEL, fg=TXT, selectcolor=BG,
                       activebackground=PANEL, activeforeground=TXT, font=(F, 10), bd=0, highlightthickness=0).pack(anchor="w")
    nrow = tk.Frame(b, bg=PANEL)
    nrow.pack(fill="x", pady=(8, 0))
    tk.Label(nrow, text="Part automatique", fg=DIM, bg=PANEL, font=(F, 10)).pack(side="left")
    tk.Scale(nrow, from_=30, to=90, resolution=5, orient="horizontal", variable=share_var, command=lambda _v: net_apply(),
             bg=PANEL, fg=TXT, troughcolor=BG, highlightthickness=0, bd=0, length=180, showvalue=True).pack(side="left", padx=8)
    tk.Label(nrow, text="%    Maximum choisi", fg=DIM, bg=PANEL, font=(F, 10)).pack(side="left")
    me = tk.Entry(nrow, textvariable=manu_var, width=6, bg=BG, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0, font=(F, 10))
    me.pack(side="left", padx=8, ipady=5, ipadx=5)
    me.bind("<Return>", net_apply)
    me.bind("<FocusOut>", net_apply)
    tk.Label(nrow, text="Mb/s", fg=DIM, bg=PANEL, font=(F, 10)).pack(side="left")
    nrow2 = tk.Frame(b, bg=PANEL)
    nrow2.pack(fill="x", pady=(10, 0))

    def measure_now():
        log_queue.put(time.strftime("%H:%M:%S  ") + "Mesure de ta connexion…")

        def run():
            up = measure_upload(server.event)
            if up > 0:
                server.cfg["up_mbps"], server.cfg["up_t"] = up, time.time()
                save_config(server.cfg)
                server.event("Ta connexion envoie environ %.0f Mb/s." % up)
            root.after(0, refresh_net)
        threading.Thread(target=run, daemon=True).start()
    button(nrow2, "Mesurer ma connexion", measure_now)
    light_var = tk.BooleanVar(value=server.cfg.get("leger", True))

    def light_toggle():
        server.cfg["leger"] = bool(light_var.get())
        save_config(server.cfg)
        refresh_net()
    tk.Checkbutton(b, text="Préparer des versions légères pour la 4G / 5G (démarrent plus vite, prennent 3 à 10 fois moins de connexion)",
                   variable=light_var, command=light_toggle, bg=PANEL, fg=TXT, selectcolor=BG, activebackground=PANEL,
                   activeforeground=TXT, font=(F, 10), bd=0, highlightthickness=0).pack(anchor="w", pady=(10, 0))

    def refresh_net():
        up = float(server.cfg.get("up_mbps") or 0)
        cap = net_cap() * 8 / 1e6
        t1 = ("Envoi de ta box : environ %.0f Mb/s" % up) if up else "Envoi de ta box : pas encore mesuré"
        t2 = ("FLIXORA en prend au plus %.0f Mb/s (environ %d personnes en même temps de loin, en version légère)" % (cap, max(1, int(cap / 2.8)))) if cap else "Pas de limite"
        lm = server.light
        t3 = ""
        if lm:
            t3 = "Versions 4G prêtes : %d" % lm.count() + (("   ·   " + lm.status) if lm.status else "")
        net_lbl.config(text=t1 + "\n" + t2 + ("\n" + t3 if t3 else ""))

    def _net_loop():
        try:
            refresh_net()
        except Exception:
            pass
        root.after(10000, _net_loop)
    root.after(3000, _net_loop)

    # ================================================================== Boutique (atelier)
    p = page("shop", "Boutique", "Boutique", "Mets tes propres cadres dans la boutique FLIXORA : une image, un nom, un prix. "
             "Ils arrivent chez tout le monde (APK, .exe, FLIXORA Web).")
    b = section(p, "Ajouter un cadre ou un effet de profil", "Cadre : ton image (PNG, JPG, WebP ou GIF animé) ; le fond et le rond du milieu deviennent "
                "transparents tout seuls. Effet de profil : une animation (GIF, WebP ou PNG animé, fond transparent) qui passe sur tout le profil.")
    shop_state = {"src": None}
    s_kind = tk.StringVar(value="f")
    prev_lbl = tk.Label(b, text="Aucune image", fg=MUTED, bg=PANEL2, font=(F, 9), width=26, height=12)
    prev_lbl.pack(side="left", padx=(0, 18), anchor="n")
    sform = tk.Frame(b, bg=PANEL)
    sform.pack(side="left", fill="x", expand=True, anchor="n")
    sform.grid_columnconfigure(1, weight=1)

    def slabel(r, t_):
        tk.Label(sform, text=t_, fg=DIM, bg=PANEL, font=(F, 10), anchor="w").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 14))

    def sentry(r, var):
        e = tk.Entry(sform, textvariable=var, bg=PANEL2, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0, font=(F, 10))
        e.grid(row=r, column=1, sticky="ew", ipady=7, ipadx=8)
        return e
    s_name, s_price, s_coll, s_desc = tk.StringVar(), tk.StringVar(value="1000"), tk.StringVar(value="Noël"), tk.StringVar()
    krow = tk.Frame(sform, bg=PANEL)
    krow.grid(row=0, column=1, sticky="w", pady=(0, 4))
    slabel(0, "Type")
    for val, txt in (("f", "Cadre de photo"), ("p", "Effet de profil"), ("b", "Bannière")):
        tk.Radiobutton(krow, text=txt, value=val, variable=s_kind, bg=PANEL, fg=TXT, selectcolor=PANEL2, activebackground=PANEL,
                       activeforeground=TXT, font=(F, 10), command=lambda: shop_state["src"] and show_prev(shop_state["src"])).pack(side="left", padx=(0, 14))
    slabel(1, "Nom"); sentry(1, s_name)
    slabel(2, "Prix (tickets)"); sentry(2, s_price)
    slabel(3, "Case")
    cbox = ttk.Combobox(sform, textvariable=s_coll, font=(F, 10))
    cbox.grid(row=3, column=1, sticky="ew", ipady=4)
    slabel(4, "Petite histoire"); sentry(4, s_desc)
    tk.Label(sform, text="Case : choisis-en une ou écris un nouveau nom pour créer une nouvelle case.", fg=MUTED, bg=PANEL, font=(F, 8)).grid(row=5, column=1, sticky="w")
    sbtns = tk.Frame(sform, bg=PANEL)
    sbtns.grid(row=6, column=1, sticky="w", pady=(12, 0))
    s_msg = tk.Label(sform, text="", fg=DIM, bg=PANEL, font=(F, 9))
    s_msg.grid(row=7, column=1, sticky="w", pady=(8, 0))

    def coll_values():
        vals = list(SHOP_COLLS)
        for it in shop_load()["items"]:
            if it["c"] not in vals:
                vals.append(it["c"])
        cbox["values"] = vals

    def show_prev(path):
        try:
            from PIL import Image as _I, ImageTk as _IT
            tmp = os.path.join(SHOP_DIR, "_apercu.img")
            os.makedirs(SHOP_DIR, exist_ok=True)
            if s_kind.get() == "b":
                # bannière : aperçu large avec la photo de profil par-dessus, comme dans l'appli
                shop_effect(path, tmp)
                im = _I.open(tmp).convert("RGBA")
                bw, bh = 320, 125
                r_ = max(bw / im.width, bh / im.height)
                im = im.resize((max(1, int(im.width * r_)), max(1, int(im.height * r_))), _I.LANCZOS)
                im = im.crop(((im.width - bw) // 2, (im.height - bh) // 2, (im.width - bw) // 2 + bw, (im.height - bh) // 2 + bh))
                bgim = _I.new("RGBA", (bw, 200), (24, 24, 28, 255))
                bgim.paste(im, (0, 0))
                from PIL import ImageDraw as _D
                _D.Draw(bgim).ellipse([18, 90, 18 + 80, 170], fill=(90, 90, 110, 255), outline=(24, 24, 28, 255), width=5)
                ph = _IT.PhotoImage(bgim)
                prev_lbl.configure(image=ph, text="", width=bw, height=200)
                prev_lbl._ph = ph
                s_msg.configure(text="Aperçu : la bannière en haut du profil (le rond gris = la photo).", fg=DIM)
                return
            if s_kind.get() == "p":
                shop_effect(path, tmp)
            else:
                shop_cutout(path, tmp)
            im = _I.open(tmp).convert("RGBA")
            im.thumbnail((200, 200), _I.LANCZOS)
            pad = _I.new("RGBA", (200, 200), (0, 0, 0, 0))
            pad.paste(im, ((200 - im.width) // 2, (200 - im.height) // 2), im)
            im = pad
            bgim = _I.new("RGBA", (200, 200), (24, 24, 28, 255))
            from PIL import ImageDraw as _D
            _D.Draw(bgim).ellipse([100 - 56, 100 - 56, 100 + 56, 100 + 56], fill=(90, 90, 110, 255))
            bgim.alpha_composite(im)
            ph = _IT.PhotoImage(bgim)
            prev_lbl.configure(image=ph, text="", width=200, height=200)
            prev_lbl._ph = ph
            s_msg.configure(text="Aperçu : le rond gris = la photo de profil.", fg=DIM)
        except Exception as e:
            s_msg.configure(text="Image impossible à lire : %s" % e, fg=ERR)

    def pick_img():
        pth = filedialog.askopenfilename(title="Choisir l'image", filetypes=[("Images et animations", "*.png *.apng *.jpg *.jpeg *.webp *.gif"), ("Tous", "*.*")])
        if not pth:
            return
        shop_state["src"] = pth
        if not s_name.get().strip():
            s_name.set(os.path.splitext(os.path.basename(pth))[0][:40])
        s_msg.configure(text="Détourage…", fg=DIM)
        root.after(50, lambda: show_prev(pth))

    def add_item():
        if not shop_state["src"]:
            s_msg.configure(text="Choisis d'abord une image.", fg=ERR)
            return
        try:
            price = int(s_price.get().strip().replace(" ", ""))
        except Exception:
            s_msg.configure(text="Le prix doit être un nombre (par exemple 1200).", fg=ERR)
            return
        src, name, coll, desc, kind = shop_state["src"], s_name.get(), s_coll.get(), s_desc.get(), s_kind.get()
        s_msg.configure(text="Ajout dans la boutique…", fg=DIM)

        def run():
            try:
                shop_add(src, name, price, coll, desc, kind)
                ok = True
            except Exception as e:
                ok = e

            def done():
                if ok is True:
                    s_msg.configure(text="✓ « %s » est dans la boutique (case %s, %s tickets)." % (name, coll, price), fg=OK)
                    server.event("Boutique : nouveau cadre « %s »" % name)
                    shop_state["src"] = None
                    s_name.set(""); s_desc.set("")
                    prev_lbl.configure(image="", text="Aucune image", width=26, height=12)
                    refresh_shop()
                else:
                    s_msg.configure(text="Erreur : %s" % ok, fg=ERR)
            root.after(0, done)
        threading.Thread(target=run, daemon=True).start()
    button(sbtns, "Choisir une image…", pick_img)
    button(sbtns, "Mettre dans la boutique", add_item, "primary")

    b = section(p, "Mes cadres", "Ce que tu as mis dans la boutique. Tu peux changer le prix ou retirer un cadre.")
    shop_list = tk.Frame(b, bg=PANEL)
    shop_list.pack(fill="x")

    def refresh_shop():
        coll_values()
        for w in shop_list.winfo_children():
            w.destroy()
        items = shop_load()["items"]
        if not items:
            tk.Label(shop_list, text="Aucun cadre pour l'instant.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
            return
        try:
            from PIL import Image as _I, ImageTk as _IT
        except Exception:
            _I = None
        for i, it in enumerate(items):
            if i:
                tk.Frame(shop_list, bg=LINE, height=1).pack(fill="x", pady=6)
            r = tk.Frame(shop_list, bg=PANEL)
            r.pack(fill="x")
            if _I:
                try:
                    im = _I.open(os.path.join(SHOP_DIR, it["id"] + ".img")).convert("RGBA").resize((56, 56), _I.LANCZOS)
                    ph = _IT.PhotoImage(im)
                    l = tk.Label(r, image=ph, bg=PANEL)
                    l._ph = ph
                    l.pack(side="left", padx=(0, 12))
                except Exception:
                    pass
            info = tk.Frame(r, bg=PANEL)
            info.pack(side="left", fill="x", expand=True)
            tk.Label(info, text=it["n"], fg=TXT, bg=PANEL, font=(FS, 10)).pack(anchor="w")
            tk.Label(info, text="%s  ·  Case %s  ·  %s tickets" % ({"p": "Effet de profil", "b": "Bannière"}.get(it.get("k"), "Cadre"), it["c"], it["p"]),
                     fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")

            def ask_price(it=it):
                from tkinter import simpledialog
                v = simpledialog.askinteger("Prix", "Nouveau prix de « %s » (en tickets) :" % it["n"], initialvalue=it["p"], minvalue=0, parent=root)
                if v is not None:
                    shop_edit(it["id"], p=v)
                    refresh_shop()

            def ask_rm(it=it):
                if messagebox.askyesno("FLIXORA Server", "Retirer « %s » de la boutique ?\nCeux qui l'ont déjà le perdront." % it["n"]):
                    shop_remove(it["id"])
                    server.event("Boutique : « %s » retiré" % it["n"])
                    refresh_shop()
            button(r, "Retirer", ask_rm, "danger", side="right", padx=(8, 0))
            button(r, "Changer le prix", ask_price, side="right", padx=(8, 0))
    refresh_shop()

    # ================================================================== Annonces
    p = page("ann", "Annonces", "Annonces", "Annonce une nouvelle série, saison ou des épisodes à venir. Tous les téléphones reçoivent une notification.")
    b = section(p, "Nouvelle annonce")
    KINDS = ["Nouvelle série", "Nouvelle saison", "Nouveaux épisodes", "Nouveau film"]
    form = tk.Frame(b, bg=PANEL)
    form.pack(fill="x")
    form.grid_columnconfigure(1, weight=1)

    def flabel(r, t_):
        tk.Label(form, text=t_, fg=DIM, bg=PANEL, font=(F, 10), anchor="w").grid(row=r, column=0, sticky="w", pady=6, padx=(0, 18))
    kind_var = tk.StringVar(value=KINDS[0])
    flabel(0, "Type")
    kbox = tk.Frame(form, bg=PANEL)
    kbox.grid(row=0, column=1, sticky="w")
    kbtns = {}

    def pick_kind(k):
        kind_var.set(k)
        for k2, w in kbtns.items():
            w.config(bg=RED if k2 == k else PANEL2, fg="black" if k2 == k else DIM)
    for k in KINDS:
        w = tk.Label(kbox, text=k, bg=PANEL2, fg=DIM, font=(FS, 9), padx=12, pady=6, cursor="hand2")
        w.pack(side="left", padx=(0, 6))
        w.bind("<Button-1>", lambda e, k=k: pick_kind(k))
        kbtns[k] = w
    pick_kind(KINDS[0])
    ann_title, ann_date, ann_msg = tk.StringVar(), tk.StringVar(), tk.StringVar()
    for r, (lab, var, hint) in enumerate((("Titre", ann_title, "Ex : Cobra Kai"),
                                          ("Date de sortie", ann_date, "JJ/MM/AAAA (laisser vide = « Bientôt »)"),
                                          ("Message", ann_msg, "Facultatif. Ex : La saison 6 arrive avec 10 épisodes")), start=1):
        flabel(r, lab)
        cell = tk.Frame(form, bg=PANEL)
        cell.grid(row=r, column=1, sticky="we", pady=4)
        tk.Entry(cell, textvariable=var, bg=PANEL2, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0,
                 font=(F, 10)).pack(fill="x", ipady=7, ipadx=8)
        tk.Label(cell, text=hint, fg=MUTED, bg=PANEL, font=(F, 8)).pack(anchor="w", pady=(2, 0))
    arow = tk.Frame(b, bg=PANEL)
    arow.pack(fill="x", pady=(12, 0))

    def publish():
        title = ann_title.get().strip()
        if not title:
            server.event("Annonce : écris un titre")
            return
        d = ann_date.get().strip()
        iso = ""
        if d:
            m = re.match(r"^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2,4})$", d)
            if not m:
                messagebox.showerror("FLIXORA Server", "Date invalide. Écris-la comme 24/12/2026, ou laisse vide.")
                return
            dd, mm, yy = int(m.group(1)), int(m.group(2)), int(m.group(3))
            yy += 2000 if yy < 100 else 0
            iso = "%04d-%02d-%02d" % (yy, mm, dd)
        lst = server.cfg.setdefault("announces", [])
        lst.insert(0, {"id": secrets.token_hex(5), "title": title[:80], "kind": kind_var.get(), "date": iso,
                       "msg": ann_msg.get().strip()[:200], "t": int(time.time())})
        save_config(server.cfg)
        ann_title.set(""); ann_date.set(""); ann_msg.set("")
        server.event("✓ Annonce publiée : %s (%s). Les téléphones la reçoivent à leur prochaine synchronisation." % (title, kind_var.get()))
        refresh_ann()
    button(arow, "Publier l'annonce", publish, "primary")

    b = section(p, "Annonces publiées", "Une annonce disparaît des téléphones 3 jours après sa date de sortie, ou quand tu la supprimes.")
    ann_box = tk.Frame(b, bg=PANEL)
    ann_box.pack(fill="x")

    def refresh_ann():
        for w in ann_box.winfo_children():
            w.destroy()
        lst = server.cfg.get("announces") or []
        if not lst:
            tk.Label(ann_box, text="Aucune annonce.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for i, a in enumerate(lst):
            if i:
                tk.Frame(ann_box, bg=LINE, height=1).pack(fill="x", pady=8)
            r = tk.Frame(ann_box, bg=PANEL)
            r.pack(fill="x")
            tk.Label(r, text=a.get("kind", "").upper(), fg="black", bg=RED, font=(FS, 7), padx=6, pady=2).pack(side="left", anchor="n", pady=2)
            info = tk.Frame(r, bg=PANEL)
            info.pack(side="left", padx=12)
            tk.Label(info, text=a.get("title", ""), fg=TXT, bg=PANEL, font=(FS, 10)).pack(anchor="w")
            when = "Bientôt"
            if a.get("date"):
                y_, m_, d_ = a["date"].split("-")
                when = "Le %s/%s/%s" % (d_, m_, y_)
            tk.Label(info, text=when + ("  ·  " + a["msg"] if a.get("msg") else ""), fg=DIM, bg=PANEL, font=(F, 9),
                     wraplength=520, justify="left").pack(anchor="w")

            def delete(aid=a.get("id"), t_=a.get("title")):
                server.cfg["announces"] = [x for x in server.cfg.get("announces") or [] if x.get("id") != aid]
                save_config(server.cfg)
                server.event("Annonce supprimée : " + (t_ or ""))
                refresh_ann()
            button(r, "Supprimer", delete, "danger", side="right", padx=(8, 0))
    refresh_ann()

    # ================================================================== Téléphones invités
    p = page("guests", "Invités", "Invités", "Les personnes connectées avec Discord (acceptées sur ton serveur Discord), sur téléphone, PC ou FLIXORA Web.")
    b = section(p, "Connectés avec Discord")
    gtop = tk.Frame(b, bg=PANEL)
    gtop.pack(fill="x", pady=(0, 10))
    g_count = tk.Label(gtop, text="", fg=DIM, bg=PANEL, font=(F, 9))
    g_count.pack(side="left")
    guest_box = tk.Frame(b, bg=PANEL)
    guest_box.pack(fill="x")

    def refresh_guests():
        for w in guest_box.winfo_children():
            w.destroy()
        keys = server.cfg.get("keys") or {}
        guests = sorted(((k, v) for k, v in list(keys.items()) if isinstance(v, dict) and v.get("kind") == "invite"),
                        key=lambda kv_: -(kv_[1].get("last") or kv_[1].get("t") or 0))
        active = sum(1 for _, v in guests if time.time() - (v.get("last") or 0) < 900)
        g_count.config(text="%d invité%s  ·  %d actif%s maintenant" % (len(guests), "s" if len(guests) > 1 else "", active, "s" if active > 1 else ""))
        if not guests:
            tk.Label(guest_box, text="Aucune invitation pour l'instant.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for i, (k, v) in enumerate(guests):
            if i:
                tk.Frame(guest_box, bg=LINE, height=1).pack(fill="x", pady=8)
            r = tk.Frame(guest_box, bg=PANEL)
            r.pack(fill="x")
            last = v.get("last")
            on = last and time.time() - last < 900
            tk.Label(r, text="●", fg=OK if on else (MUTED if last else WARN), bg=PANEL, font=(F, 10)).pack(side="left", anchor="n", pady=2)
            info = tk.Frame(r, bg=PANEL)
            info.pack(side="left", padx=(10, 0))
            title = v.get("who") or "Invité"
            if v.get("acc") and v.get("acc") != title:
                title += "  (%s)" % v["acc"]
            tk.Label(info, text=title, fg=TXT, bg=PANEL, font=(FS, 10)).pack(anchor="w")
            dev_ = v.get("phone") or ""
            parts = [("PC" if v.get("pc") or dev_.upper().startswith("PC") else "Téléphone") + (" de " + (v.get("acc") or v.get("who")) if (v.get("acc") or v.get("who")) else "") +
                     (" (%s)" % dev_ if dev_ and not dev_.upper().startswith("PC") else "") if (dev_ or v.get("last")) else "Appareil inconnu",
                     ("Vu " + ago(last)) if last else "Invitation pas encore utilisée",
                     "Invité le " + time.strftime("%d/%m/%Y", time.localtime(v.get("t") or 0))]
            if v.get("ip"):
                parts.append(v["ip"])
            tk.Label(info, text="  ·  ".join(parts), fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")

            def revoke(k=k, who=title):
                if not messagebox.askyesno("FLIXORA Server", "Retirer l'accès de %s ?\nSon appareil (téléphone ou PC) ne pourra plus regarder tes films." % who, icon="warning"):
                    return
                v_ = (server.cfg.get("keys") or {}).get(k) or {}
                uid_ = v_.get("discord") or (k.split(":")[1] if k.startswith("dc:") and k.count(":") >= 2 else "")
                if uid_:
                    server.revoke_access(uid_, v_.get("who") or who)
                else:
                    (server.cfg.get("keys") or {}).pop(k, None)
                    save_config(server.cfg)
                server.event("Accès retiré : " + who + "  (tu peux le remettre dans « Accès retirés »)")
                refresh_guests()
                refresh_removed()
            button(r, "Retirer l'accès", revoke, "danger", side="right", padx=(8, 0))

    # ---------------------------------------------------------- accès retirés : les remettre
    b = section(p, "Accès retirés", "Ceux qui ont déjà utilisé FLIXORA mais n'y ont plus accès. « Remettre l'accès » leur rend le rôle "
                "FLIXORA sur ton serveur Discord : leur progression et leurs tickets sont toujours là.")
    rtop = tk.Frame(b, bg=PANEL)
    rtop.pack(fill="x", pady=(0, 8))
    r_info = tk.Label(rtop, text="", fg=DIM, bg=PANEL, font=(F, 9))
    r_info.pack(side="left")
    removed_box = tk.Frame(b, bg=PANEL)
    removed_box.pack(fill="x")

    def show_removed(found):
        for w in removed_box.winfo_children():
            w.destroy()
        r_info.config(text=("%d personne%s sans accès" % (len(found), "s" if len(found) > 1 else "")) if found else "Personne n'a perdu son accès.")
        for i, (uid, r) in enumerate(sorted(found.items(), key=lambda kv_: kv_[1]["who"].lower())):
            if i:
                tk.Frame(removed_box, bg=LINE, height=1).pack(fill="x", pady=6)
            row_ = tk.Frame(removed_box, bg=PANEL)
            row_.pack(fill="x")
            inf = tk.Frame(row_, bg=PANEL)
            inf.pack(side="left")
            tk.Label(inf, text=r["who"], fg=TXT, bg=PANEL, font=(FS, 10)).pack(anchor="w")
            tk.Label(inf, text=r["why"] + "  ·  Discord …" + uid[-4:], fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")

            def give(uid=uid, who=r["who"]):
                def run():
                    ok, err = server.restore_access(uid)
                    server.event(("✓ Accès remis à " + who) if ok else ("Impossible de remettre l'accès à %s : %s" % (who, err)))
                    root.after(0, refresh_removed)
                    root.after(0, refresh_guests)
                threading.Thread(target=run, daemon=True).start()
            button(row_, "Remettre l'accès", give, side="right", padx=(8, 0))
        if len(found) > 1:
            def give_all():
                if not messagebox.askyesno("FLIXORA Server", "Remettre l'accès aux %d personnes de la liste ?" % len(found)):
                    return
                def run():
                    n = 0
                    for uid in list(found):
                        ok, _ = server.restore_access(uid)
                        n += 1 if ok else 0
                        time.sleep(0.3)
                    server.event("✓ Accès remis à %d personne%s" % (n, "s" if n > 1 else ""))
                    root.after(0, refresh_removed)
                    root.after(0, refresh_guests)
                threading.Thread(target=run, daemon=True).start()
            tk.Frame(removed_box, bg=LINE, height=1).pack(fill="x", pady=8)
            button(removed_box, "Remettre l'accès à tout le monde", give_all, "primary")

    def refresh_removed():
        r_info.config(text="Recherche sur ton serveur Discord…")

        def run():
            try:
                found = server.removed_scan()
            except Exception as e:
                found = {}
                server.event("Accès retirés : recherche impossible (%s)" % str(e)[:60])
            root.after(0, lambda: show_removed(found))
        threading.Thread(target=run, daemon=True).start()
    button(rtop, "Actualiser", refresh_removed, side="right")
    root.after(4000, refresh_removed)

    # ---------------------------------------------------------- demandes de films (page « Demandes » des invités)
    b = section(p, "Demandes", "Les films et séries que tes invités te demandent (page « Demandes » sur le site, l'appli et le .exe). "
                "Quand tu ajoutes le titre dans tes dossiers, la demande passe toute seule à « Ajouté ».")
    rq_lb = tk.Listbox(b, height=7, bg=BG, fg=TXT, selectbackground=RED, selectforeground="black", relief="flat",
                       highlightthickness=0, bd=0, font=(F, 10), activestyle="none", exportselection=False)
    rq_lb.pack(fill="x", pady=(0, 8))
    rq_rows = {"l": []}

    def rq_fill():
        try:
            items = server.requests_public()
        except Exception:
            items = []
        rq_rows["l"] = items
        rq_lb.delete(0, "end")
        lab = {"wait": "⏳ En attente", "ok": "✓ Ajouté", "no": "✕ Refusé"}
        for r in items:
            rq_lb.insert("end", "%s   ·   %s   ·   par %s%s" % (lab.get(r["st"], r["st"]), r["t"], r["name"] or "?", ("   —   « %s »" % r["n"]) if r["n"] else ""))
        if not items:
            rq_lb.insert("end", "Aucune demande pour l'instant.")

    def rq_set(st):
        sel = rq_lb.curselection()
        if not sel or sel[0] >= len(rq_rows["l"]):
            return
        server.request_state(rq_rows["l"][sel[0]]["id"], st)
        rq_fill()
    rqb = tk.Frame(b, bg=PANEL)
    rqb.pack(fill="x")
    button(rqb, "C'est ajouté", lambda: rq_set("ok"), "primary")
    button(rqb, "Refuser", lambda: rq_set("no"))
    button(rqb, "Supprimer", lambda: rq_set("del"), "ghost")
    button(rqb, "Actualiser", rq_fill, "ghost", side="right")
    root.after(4500, rq_fill)

    # ---------------------------------------------------------- comptes e-mail (sans Discord)
    b = section(p, "Comptes avec un e-mail", "Ceux qui n'ont pas Discord créent un compte avec leur e-mail et un mot de passe "
                "(sur le site, l'appli ou le .exe). Personne n'entre sans que tu acceptes ici.")
    mtop = tk.Frame(b, bg=PANEL)
    mtop.pack(fill="x", pady=(0, 8))
    m_info = tk.Label(mtop, text="", fg=DIM, bg=PANEL, font=(F, 9))
    m_info.pack(side="left")
    mail_box = tk.Frame(b, bg=PANEL)
    mail_box.pack(fill="x")
    m_seen = {"sig": None}

    def refresh_mail(force=False):
        accs = server.mail_accounts()
        sig = json.dumps([(e, a.get("state"), a.get("name")) for e, a in sorted(accs.items())])
        if sig == m_seen["sig"] and not force:
            return
        m_seen["sig"] = sig
        for w in mail_box.winfo_children():
            w.destroy()
        wait = [(e, a) for e, a in accs.items() if a.get("state") == "wait"]
        m_info.config(text=("%d demande%s en attente  ·  " % (len(wait), "s" if len(wait) > 1 else "") if wait else "") +
                      "%d compte%s e-mail" % (len(accs), "s" if len(accs) > 1 else ""))
        order = sorted(accs.items(), key=lambda kv: ({"wait": 0, "ok": 1}.get(kv[1].get("state"), 2), -(kv[1].get("t") or 0)))
        for i, (em, a) in enumerate(order):
            if i:
                tk.Frame(mail_box, bg=LINE, height=1).pack(fill="x", pady=6)
            row_ = tk.Frame(mail_box, bg=PANEL)
            row_.pack(fill="x")
            inf = tk.Frame(row_, bg=PANEL)
            inf.pack(side="left")
            st_ = {"wait": "⏳ attend ton accord", "ok": "✓ a accès", "no": "✕ refusé"}.get(a.get("state"), a.get("state"))
            tk.Label(inf, text=a.get("name") or em, fg=TXT, bg=PANEL, font=(FS, 10)).pack(anchor="w")
            tk.Label(inf, text="%s  ·  %s  ·  demandé le %s" % (em, st_, time.strftime("%d/%m/%Y", time.localtime(a.get("t") or 0))),
                     fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")

            def act(em=em, state="ok", label=""):
                if state == "del" and not messagebox.askyesno("FLIXORA Server", "Supprimer le compte %s ?\nSa progression reste sur le PC." % em):
                    return
                server.mail_set_state(em, state)
                server.event(label % em)
                refresh_mail(True)
            if a.get("state") != "ok":
                button(row_, "Accepter", lambda em=em: act(em, "ok", "✓ Compte e-mail accepté : %s"), "primary", side="right", padx=(8, 0))
            if a.get("state") == "wait":
                button(row_, "Refuser", lambda em=em: act(em, "no", "Compte e-mail refusé : %s"), "danger", side="right", padx=(8, 0))
            elif a.get("state") == "ok":
                button(row_, "Retirer l'accès", lambda em=em: act(em, "no", "Accès retiré au compte e-mail %s"), "danger", side="right", padx=(8, 0))
            else:
                button(row_, "Supprimer", lambda em=em: act(em, "del", "Compte e-mail supprimé : %s"), "ghost", side="right", padx=(8, 0))
        if not accs:
            tk.Label(mail_box, text="Personne n'a encore créé de compte avec un e-mail.", fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")

    def mail_tick():
        try:
            refresh_mail()
        except Exception:
            pass
        root.after(5000, mail_tick)
    button(mtop, "Actualiser", lambda: refresh_mail(True), side="right")
    root.after(3000, mail_tick)

    # ================================================================== Comptes
    p = page("acc", "Comptes", "Comptes", "Chaque personne se connecte sur son téléphone (Discord ou e-mail) et a sa propre progression.")
    b = section(p, "Comptes")
    acc_box = tk.Frame(b, bg=PANEL)
    acc_box.pack(fill="x")
    b = section(p, "Tickets", "Règle le nombre de tickets d'un compte. Le téléphone le reçoit à sa prochaine synchronisation.")
    trow = tk.Frame(b, bg=PANEL)
    trow.pack(fill="x")
    who_var = tk.StringVar()
    who_menu = tk.OptionMenu(trow, who_var, "")
    who_menu.config(bg=PANEL2, fg=TXT, activebackground=LINE, activeforeground=TXT, relief="flat",
                    highlightthickness=0, font=(F, 10), bd=0, padx=10, pady=5)
    who_menu["menu"].config(bg=PANEL2, fg=TXT, activebackground=RED, activeforeground="black", bd=0)
    who_menu.pack(side="left")
    tick_var = tk.StringVar(value=str((server.cfg.get("tickets_cmd") or {}).get("value", "")))
    tk.Entry(trow, textvariable=tick_var, width=9, bg=PANEL2, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0,
             font=(F, 11), justify="center").pack(side="left", padx=10, ipady=6)
    acc_ids = {}

    def acc_label(acc):
        a = server.accounts.get(acc) or {}
        return (a.get("name") or "Compte " + acc[-4:]) + ("  (propriétaire)" if acc == server.cfg.get("owner_acc") else "")

    def refresh_accounts():
        for w in acc_box.winfo_children():
            w.destroy()
        accs = sorted(server.accounts.items(), key=lambda kv_: -(kv_[1].get("last") or 0))
        if not accs:
            tk.Label(acc_box, text="Aucun compte pour l'instant.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for i, (acc, a) in enumerate(accs):
            if i:
                tk.Frame(acc_box, bg=LINE, height=1).pack(fill="x", pady=6)
            r = tk.Frame(acc_box, bg=PANEL)
            r.pack(fill="x")
            blocked = a.get("blocked")
            info = tk.Frame(r, bg=PANEL)
            info.pack(side="left")
            tk.Label(info, text=acc_label(acc), fg=ERR if blocked else TXT, bg=PANEL, font=(FS, 10)).pack(anchor="w")
            try:
                prog_ = server.store_get("progress", acc)
                n_cours = sum(1 for v in (prog_ or {}).values() if isinstance(v, dict) and v.get("p", 0) > 0 and not v.get("w"))
                n_vus = sum(1 for v in (prog_ or {}).values() if isinstance(v, dict) and v.get("w"))
            except Exception:
                n_cours = n_vus = 0
            tk.Label(info, text="%s%s  ·  %s  ·  %d en cours, %d vus  ·  %s tickets%s" % (
                "E-mail  ·  " if a.get("mail") else "", a.get("phone", "?"), ago(a.get("last")), n_cours, n_vus,
                a.get("tickets") if a.get("tickets") is not None else "?", "  ·  Bloqué" if blocked else ""),
                     fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")
            if acc != server.cfg.get("owner_acc"):
                def toggle(acc=acc):
                    server.accounts[acc]["blocked"] = not server.accounts[acc].get("blocked")
                    server.save_accounts()
                    server.event(("Compte bloqué : " if server.accounts[acc]["blocked"] else "Compte débloqué : ") + acc_label(acc))
                    refresh_accounts()
                button(r, "Débloquer" if blocked else "Bloquer", toggle, "secondary" if blocked else "danger", side="right", padx=(8, 0))


                if a.get("mail") and a.get("key"):
                    def reset(acc=acc):
                        server.accounts[acc].pop("key", None)
                        server.save_accounts()
                        server.event("Mot de passe réinitialisé pour %s : le prochain utilisé deviendra le nouveau" % acc_label(acc))
                        refresh_accounts()
                    button(r, "Réinitialiser le mot de passe", reset, side="right", padx=(8, 0))
        menu = who_menu["menu"]
        menu.delete(0, "end")
        acc_ids.clear()
        for acc, a in accs or [("", {})]:
            lab = acc_label(acc) if acc else "Ton compte"
            acc_ids[lab] = acc
            menu.add_command(label=lab, command=lambda l=lab: who_var.set(l))
        if who_var.get() not in acc_ids:
            who_var.set(next(iter(acc_ids)))
    refresh_accounts()

    def set_tickets():
        try:
            n = max(0, min(10 ** 7, int(tick_var.get().strip())))
        except ValueError:
            server.event("Tickets : entre un nombre (ex : 500)")
            return
        server.set_tickets(acc_ids.get(who_var.get(), ""), n)
        server.event("✓ Tickets de %s réglés sur %d" % (who_var.get(), n))
    button(trow, "Appliquer", set_tickets, "primary")

    # ================================================================== Journal
    p = page("log", "Journal", "Journal", "Tout ce que fait le serveur, en direct.")
    log = tk.Text(p, bg=PANEL, fg=TXT, relief="flat", font=(MONO, 9), height=30, bd=0, padx=14, pady=12, state="disabled",
                  highlightbackground=LINE, highlightthickness=1)
    log.pack(fill="both", expand=True)
    for t_ in (log, mini_log):
        t_.tag_config("ok", foreground=OK)
        t_.tag_config("err", foreground=ERR)

    # ================================================================== Paramètres
    # ================================================================== Stockage
    p = page("store", "Stockage", "Stockage et autres serveurs",
             "Mets tes films ailleurs que sur ce PC : ils apparaissent quand même dans FLIXORA.")
    b = section(p, "Autres serveurs FLIXORA",
                "Un autre PC (chez toi ou ailleurs) avec FLIXORA Server garde ses films sur son disque. "
                "Ici, ils s'ajoutent à ta bibliothèque : téléphones et FLIXORA Web voient tout au même endroit.\n"
                "Sur l'autre PC : Invités → Inviter → copie le code FLIXORA-…, puis colle-le ici.")
    peers_box = tk.Frame(b, bg=PANEL)
    peers_box.pack(fill="x")
    prow = tk.Frame(b, bg=PANEL)
    prow.pack(fill="x", pady=(10, 0))
    peer_entry = tk.Entry(prow, bg=PANEL2, fg=TXT, insertbackground=TXT, relief="flat", font=(MONO, 10))
    peer_entry.pack(side="left", fill="x", expand=True, ipady=7, padx=(0, 8))
    peer_msg = tk.Label(b, text="", fg=DIM, bg=PANEL, font=(F, 9), anchor="w", justify="left", wraplength=680)
    peer_msg.pack(fill="x", pady=(6, 0))

    def refresh_peers():
        for w in peers_box.winfo_children():
            w.destroy()
        st = server.peers.status()
        if not st:
            tk.Label(peers_box, text="Aucun autre serveur pour l'instant.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for it in st:
            r = tk.Frame(peers_box, bg=PANEL2)
            r.pack(fill="x", pady=2)
            tk.Label(r, text="●", fg=OK if it["ok"] else ERR, bg=PANEL2, font=(F, 10)).pack(side="left", padx=(10, 6), pady=8)
            tk.Label(r, text=it["name"], fg=TXT, bg=PANEL2, font=(FS, 10)).pack(side="left")
            tk.Label(r, text=("  %d titres" % it["n"]) if it["ok"] else "  hors ligne (ses films reviendront quand il sera allumé)",
                     fg=DIM, bg=PANEL2, font=(F, 9)).pack(side="left")
            button(r, "Retirer", lambda u=it["url"]: remove_peer(u), "danger", side="right", padx=(0, 6))

    def add_peer():
        code = peer_entry.get().strip()
        peer_msg.config(text="Connexion à l'autre serveur…", fg=DIM)

        def run():
            try:
                np_ = Peers.from_invite(code)
                lst = [x for x in (server.cfg.get("peers") or []) if x.get("key") != np_["key"]]
                server.cfg["peers"] = lst + [np_]
                save_config(server.cfg)
                server.peers.refresh()
                root.after(0, lambda: (peer_entry.delete(0, "end"), refresh_peers(),
                                       peer_msg.config(text="✓ « %s » ajouté. Ses films arrivent dans l'appli." % np_["name"], fg=OK)))
                server.event("Autre serveur ajouté : " + np_["name"])
            except Exception as e:
                root.after(0, lambda m=str(e): peer_msg.config(text=m, fg=ERR))
        threading.Thread(target=run, daemon=True).start()

    def remove_peer(url):
        server.cfg["peers"] = [x for x in (server.cfg.get("peers") or []) if x.get("url") != url]
        save_config(server.cfg)
        threading.Thread(target=server.peers.refresh, daemon=True).start()
        root.after(600, refresh_peers)
    button(prow, "Ajouter un autre serveur", add_peer, "primary", padx=0)

    # ------------------------------------------------ films par lien (Google Drive ou lien direct)
    b = section(p, "Films par lien",
                "Colle le lien d'un film : Google Drive (Partager → « Tous les utilisateurs disposant du lien ») "
                "ou un lien direct vers un fichier .mp4 / .mkv. FLIXORA lit le fichier d'origine, dans sa vraie qualité "
                "(1080p si le film est en 1080p), pas l'aperçu flou de Google Drive. Rien n'est copié sur ton PC.\n"
                "Pour un épisode de série, mets S01E01 dans le titre (ex : « Lupin S01E01 »).")
    link_box = tk.Frame(b, bg=PANEL)
    link_box.pack(fill="x")
    lf = tk.Frame(b, bg=PANEL)
    lf.pack(fill="x", pady=(10, 0))
    link_vars = {}
    for lk, ll in (("url", "Lien du film (https://…)"), ("title", "Titre (facultatif)")):
        r = tk.Frame(lf, bg=PANEL)
        r.pack(fill="x", pady=2)
        tk.Label(r, text=ll, fg=DIM, bg=PANEL, font=(F, 9), width=26, anchor="w").pack(side="left")
        le = tk.Entry(r, bg=PANEL2, fg=TXT, insertbackground=TXT, relief="flat", font=(F, 10))
        le.pack(side="left", fill="x", expand=True, ipady=5)
        link_vars[lk] = le
    link_msg = tk.Label(b, text="", fg=DIM, bg=PANEL, font=(F, 9), anchor="w", justify="left", wraplength=680)
    link_msg.pack(fill="x", pady=(6, 0))

    def refresh_links():
        for w in link_box.winfo_children():
            w.destroy()
        lst = server.links.list()
        if not lst:
            tk.Label(link_box, text="Aucun film par lien pour l'instant.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for x in lst:
            r = tk.Frame(link_box, bg=PANEL2)
            r.pack(fill="x", pady=2)
            tk.Label(r, text="●", fg=OK, bg=PANEL2, font=(F, 10)).pack(side="left", padx=(10, 6), pady=8)
            tk.Label(r, text=x.get("title") or x.get("name") or "Film", fg=TXT, bg=PANEL2, font=(FS, 10)).pack(side="left")
            src = "Google Drive" if LinkFilms.drive_id(x["url"]) else urllib.parse.urlsplit(x["url"]).hostname or ""
            sz = x.get("size") or 0
            tk.Label(r, text="  %s · %s" % (src, ("%.1f Go" % (sz / 1e9)) if sz >= 1e9 else ("%d Mo" % (sz / 1e6))),
                     fg=DIM, bg=PANEL2, font=(F, 9)).pack(side="left")
            button(r, "Retirer", lambda u=x["url"]: remove_link(u), "danger", side="right", padx=(0, 6))

    def add_link():
        url, title = link_vars["url"].get().strip(), link_vars["title"].get().strip()
        link_msg.config(text="Vérification du lien…", fg=DIM)

        def run():
            try:
                direct, size, name = LinkFilms.check(url)
                lst = [x for x in (server.cfg.get("links") or []) if x.get("url") != url]
                lst.append({"url": url, "direct": direct, "size": size, "name": name,
                            "title": title or os.path.splitext(name)[0] or "Film", "added": int(time.time())})
                server.cfg["links"] = lst
                save_config(server.cfg)
                server.event("Film ajouté par lien : " + (title or name))
                server.library.scan()
                server.refresh_stats()
                threading.Thread(target=server.links.prefetch, daemon=True).start()
                root.after(0, lambda: ([link_vars[k].delete(0, "end") for k in link_vars], refresh_links(),
                                       link_msg.config(text="✓ « %s » ajouté : il est dans l'appli (%s)." % (
                                           title or name, ("%.1f Go" % (size / 1e9)) if size >= 1e9 else ("%d Mo" % (size / 1e6)) if size else "taille inconnue"), fg=OK)))
            except Exception as e:
                root.after(0, lambda m=str(e): link_msg.config(text=m, fg=ERR))
        threading.Thread(target=run, daemon=True).start()

    def remove_link(url):
        server.cfg["links"] = [x for x in (server.cfg.get("links") or []) if x.get("url") != url]
        save_config(server.cfg)
        threading.Thread(target=lambda: (server.library.scan(), server.refresh_stats()), daemon=True).start()
        refresh_links()
    tk.Frame(b, bg=PANEL, height=6).pack()
    button(b, "Ajouter le film", add_link, "primary")
    refresh_links()

    # ------------------------------------------------ ancien stockage en ligne (retiré) : seulement « Retirer »
    old_box_wrap = tk.Frame(p, bg=BG)
    old_box_wrap.pack(fill="x")
    dav_box = None

    def refresh_dav():
        for w in old_box_wrap.winfo_children():
            w.destroy()
        st = server.dav.status()
        if not st:
            return
        ob = section(old_box_wrap, "Stockage en ligne (ancien)",
                     "Le stockage en ligne a été retiré de FLIXORA (trop lent). Les films déjà dessus restent lisibles "
                     "jusqu'à ce que tu cliques « Retirer ». Rien n'est effacé sur le site : retélécharge-les sur ton PC "
                     "si tu veux les garder dans FLIXORA.")
        for it in st:
            r = tk.Frame(ob, bg=PANEL2)
            r.pack(fill="x", pady=2)
            tk.Label(r, text="●", fg=OK if it["ok"] else ERR, bg=PANEL2, font=(F, 10)).pack(side="left", padx=(10, 6), pady=8)
            tk.Label(r, text=it["name"], fg=TXT, bg=PANEL2, font=(FS, 10)).pack(side="left")
            tk.Label(r, text="  %d vidéos" % it["n"], fg=DIM, bg=PANEL2, font=(F, 9)).pack(side="left")
            button(r, "Retirer", lambda u=it["url"], us=it["user"]: remove_dav(u, us), "danger", side="right", padx=(0, 6))

    def remove_dav(url, user):
        server.cfg["dav"] = [x for x in (server.cfg.get("dav") or []) if not (x.get("url") == url and x.get("user", "") == user)]
        save_config(server.cfg)
        threading.Thread(target=server.dav.refresh, daemon=True).start()
        root.after(800, refresh_dav)

    b = section(p, "Clé USB et dossiers en plus",
                "Clé USB ou disque externe : crée un dossier FLIXORA dessus (avec Films et Séries dedans) et branche-la : "
                "FLIXORA l'ajoute tout seul, et la retrouve même si Windows change sa lettre (E:, F:…). "
                "Débranchée, ses films sont juste cachés et reviennent quand tu la rebranches : rien n'est jamais supprimé ni déplacé. "
                "Tu peux aussi ajouter n'importe quel autre dossier.")
    extra_box = tk.Frame(b, bg=PANEL)
    extra_box.pack(fill="x")

    def refresh_extra():
        for w in extra_box.winfo_children():
            w.destroy()
        lst = server.cfg.get("extra_folders") or []
        if not lst:
            tk.Label(extra_box, text="Aucun dossier en plus.", fg=MUTED, bg=PANEL, font=(F, 10)).pack(anchor="w")
        for f in lst:
            r = tk.Frame(extra_box, bg=PANEL2)
            r.pack(fill="x", pady=2)
            ok = os.path.isdir(f)
            tk.Label(r, text="●", fg=OK if ok else ERR, bg=PANEL2, font=(F, 10)).pack(side="left", padx=(10, 6), pady=8)
            tk.Label(r, text=f, fg=TXT, bg=PANEL2, font=(MONO, 9)).pack(side="left")
            if not ok:
                tk.Label(r, text="  introuvable", fg=DIM, bg=PANEL2, font=(F, 9)).pack(side="left")
            button(r, "Retirer", lambda x=f: remove_extra(x), "danger", side="right", padx=(0, 6))

    def rescan():
        threading.Thread(target=lambda: (server.library.scan(), server.refresh_stats()), daemon=True).start()

    def add_extra():
        pth = filedialog.askdirectory(title="Choisir un dossier de films en plus")
        if not pth:
            return
        pth = os.path.normpath(pth)
        if os.path.abspath(pth).lower() == os.path.abspath(server.cfg["folder"]).lower():
            return
        lst = server.cfg.setdefault("extra_folders", [])
        if pth not in lst:
            lst.append(pth)
            mt = server.usb.describe(pth)
            if mt:
                server.cfg.setdefault("extra_meta", {})[pth] = mt
            save_config(server.cfg)
            server.event("Dossier en plus : " + pth)
        refresh_extra()
        rescan()

    def remove_extra(f):
        server.cfg["extra_folders"] = [x for x in (server.cfg.get("extra_folders") or []) if x != f]
        save_config(server.cfg)
        refresh_extra()
        rescan()
    tk.Frame(b, bg=PANEL, height=8).pack()
    button(b, "Ajouter un dossier", add_extra, "primary")
    refresh_peers()
    refresh_extra()
    refresh_dav()

    def tick_store():
        if current["p"] == "store" or tick_store.__dict__.setdefault("first", True):
            tick_store.first = False
            refresh_peers()
            refresh_extra()
            refresh_dav()
        root.after(30000, tick_store)
    root.after(4000, tick_store)

    # ================================================================== Mes titres (genres et affiches)
    p = page("mine", "Mes titres", "Mes titres", "Choisis l'affiche de chaque film et série, vois où il se trouve, ou retire-le de FLIXORA (sans supprimer le fichier).")

    def rescan_bg(msg):
        log_queue.put(time.strftime("%H:%M:%S  ") + msg)
        threading.Thread(target=server.library.scan, daemon=True).start()

    b = section(p, "Affiches automatiques",
                "Activé : FLIXORA cherche une affiche sur Internet seulement pour les titres où tu n'as pas mis d'image. "
                "Désactivé : jamais d'affiche d'Internet, seulement les tiennes (ou une image tirée de la vidéo). Tes choix passent toujours avant.")
    auto_var = tk.BooleanVar(value=perso().get("auto_posters", True))

    def auto_toggle():
        perso()["auto_posters"] = bool(auto_var.get())
        perso_save()
        rescan_bg("Affiches automatiques " + ("activées" if auto_var.get() else "désactivées"))
    tk.Checkbutton(b, text="Chercher les affiches sur Internet", variable=auto_var, command=auto_toggle, bg=PANEL, fg=TXT,
                   selectcolor=BG, activebackground=PANEL, activeforeground=TXT, font=(F, 10), bd=0, highlightthickness=0).pack(anchor="w")

    b = section(p, "Modifier ou retirer un titre", "Clique sur un film, une série ou une vidéo : tu vois où il se trouve. "
                "« Retirer de FLIXORA » le cache partout sans toucher au fichier (doublons, vidéos en trop…).")
    wrap = tk.Frame(b, bg=PANEL)
    wrap.pack(fill="x")
    left = tk.Frame(wrap, bg=PANEL)
    left.pack(side="left", fill="y")
    q_var = tk.StringVar()
    tk.Label(left, text="Rechercher un titre", fg=DIM, bg=PANEL, font=(F, 9)).pack(anchor="w")
    tk.Entry(left, textvariable=q_var, bg=BG, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0,
             font=(F, 10), width=30).pack(fill="x", ipady=6, ipadx=6)
    lb = tk.Listbox(left, height=18, bg=BG, fg=TXT, selectbackground=RED, selectforeground="black", relief="flat",
                    highlightthickness=0, bd=0, font=(F, 10), activestyle="none", exportselection=False, width=28)
    lb.pack(fill="both", expand=True, pady=(8, 0))
    right = tk.Frame(wrap, bg=PANEL)
    right.pack(side="left", fill="both", expand=True, padx=(20, 0))
    shown = {"items": [], "it": None, "img": None}

    def titles():
        lib_ = server.library
        its = [i for i in (getattr(lib_, "all_items", None) or getattr(lib_, "local_items", None) or []) if i.get("type") in ("film", "serie")]
        try:
            its = its + [dict(i, peer=1) for i in server.peers.items() if i.get("type") in ("film", "serie")]
        except Exception:
            pass
        qn = norm(q_var.get())
        if qn:
            its = [i for i in its if qn in norm(i.get("title", ""))]
        return sorted(its, key=lambda i: norm(i.get("title", "")))

    def fill_list(*_):
        shown["items"] = titles()
        lb.delete(0, "end")
        for i in shown["items"]:
            mine = perso()["titles"].get(perso_key(i)) or {}
            mark = "  ★" if mine.get("img") or mine.get("yt") else ""
            gone = i.get("id") in server.library.hidden()
            lb.insert("end", ("✕ retiré  ·  " if gone else "") + ("Série  ·  " if i.get("type") == "serie" else "Vidéo  ·  " if i.get("kind") == "video" else "Film  ·  ") +
                      i.get("title", "?") + (" (%s)" % i["year"] if i.get("year") else "") + mark)
            if gone:
                lb.itemconfig("end", fg=DIM)
    q_var.trace_add("write", fill_list)

    t_lbl = tk.Label(right, text="Choisis un titre dans la liste", fg=TXT, bg=PANEL, font=(FS, 13), anchor="w", justify="left")
    t_lbl.pack(anchor="w")
    row = tk.Frame(right, bg=PANEL)
    row.pack(fill="x", pady=(10, 0))
    poster = tk.Label(row, bg=BG, width=18, height=12, fg=DIM, font=(F, 9), text="Affiche")
    poster.pack(side="left", anchor="n")
    pinfo = tk.Frame(row, bg=PANEL)
    pinfo.pack(side="left", fill="both", expand=True, padx=(16, 0))
    img_lbl = tk.Label(pinfo, text="", fg=DIM, bg=PANEL, font=(F, 9), justify="left", wraplength=360, anchor="w")
    img_lbl.pack(anchor="w")
    prow = tk.Frame(pinfo, bg=PANEL)
    prow.pack(anchor="w", pady=(8, 0))
    tk.Label(right, text="Bande-annonce (si ce n'est pas la bonne, colle le lien YouTube de la bonne)", fg=DIM, bg=PANEL,
             font=(FS, 10)).pack(anchor="w", pady=(16, 4))
    yrow = tk.Frame(right, bg=PANEL)
    yrow.pack(fill="x")
    yt_var = tk.StringVar()
    tk.Entry(yrow, textvariable=yt_var, bg=BG, fg=TXT, insertbackground=TXT, relief="flat", highlightthickness=0, bd=0,
             font=(F, 10)).pack(side="left", fill="x", expand=True, ipady=6, ipadx=6)

    def set_trailer():
        it = shown["it"]
        if not it:
            return
        u_ = yt_var.get().strip()
        if u_ and not yt_id(u_):
            messagebox.showerror("FLIXORA Server", "Ce n'est pas un lien YouTube valable.\nExemple : https://www.youtube.com/watch?v=xxxxxxxxxxx")
            return
        t_ = perso()["titles"].setdefault(perso_key(it), {"title": it.get("title", "")})
        if u_:
            t_["yt"] = u_
        else:
            t_.pop("yt", None)
        perso_save()
        fill_list()
        rescan_bg(("Bande-annonce choisie pour %s : téléchargement en cours…" if u_ else "Bande-annonce automatique remise : %s") % it.get("title", ""))
    button(yrow, "Utiliser ce lien", set_trailer, "primary", padx=(8, 0))

    def show_poster(path):
        shown["img"] = None
        poster.config(image="", text="Affiche", width=18, height=12)
        if not path or not os.path.isfile(path):
            return
        try:
            from PIL import Image as _I, ImageTk as _IT
            im = _I.open(path)
            im.thumbnail((140, 210))
            shown["img"] = _IT.PhotoImage(im)
        except Exception:
            src_ = path
            ff_ = server.library.ffmpeg
            if not path.lower().endswith(".png") and ff_:      # sans Pillow : ffmpeg fait un petit PNG pour l'aperçu
                src_ = os.path.join(server.library.cache_dir, "apercu_affiche.png")
                try:
                    subprocess.run([ff_, "-y", "-loglevel", "error", "-i", path, "-vf", "scale=-2:210", "-frames:v", "1", src_],
                                   timeout=20, creationflags=NO_WINDOW)
                except Exception:
                    src_ = path
            try:
                ph = tk.PhotoImage(file=src_)
                f_ = max(1, ph.height() // 210)
                shown["img"] = ph.subsample(f_, f_)
            except Exception:
                shown["img"] = None
        if shown["img"]:
            poster.config(image=shown["img"], text="", width=0, height=0)

    def select(_=None):
        sel = lb.curselection()
        if not sel:
            return
        it = shown["items"][sel[0]]
        shown["it"] = it
        mine = perso()["titles"].get(perso_key(it)) or {}
        t_lbl.config(text=it.get("title", "?") + ("  (%s)" % it["year"] if it.get("year") else "") +
                     ("  ·  Série" if it.get("type") == "serie" else "  ·  Film"))
        yt_var.set(mine.get("yt", ""))
        cur = server.library.images.get(it.get("id"))
        img_lbl.config(text=("Ton affiche à toi" if mine.get("img") else "Affiche automatique" if cur else "Pas encore d'affiche") +
                       ("\n" + os.path.basename(cur) if cur else ""))
        src_l, src_p = server.library.source_of(it)
        where_lbl.config(text="Où il est : " + src_l + ("\n" + src_p if src_p else ""))
        hide_btn.config(text="Remettre dans FLIXORA" if it.get("id") in server.library.hidden() else "Retirer de FLIXORA")
        show_poster(cur)
    lb.bind("<<ListboxSelect>>", select)

    def pick_img():
        it = shown["it"]
        if not it:
            return
        f_ = filedialog.askopenfilename(title="Choisir l'affiche de « %s »" % it.get("title", ""),
                                        filetypes=[("Images", "*.jpg *.jpeg *.png *.webp"), ("Tous les fichiers", "*.*")])
        if not f_:
            return
        try:
            perso_set(it, img_src=f_)
        except Exception as e:
            messagebox.showerror("FLIXORA Server", "Impossible d'utiliser cette image :\n%s" % e)
            return
        show_poster(f_)
        img_lbl.config(text="Ton affiche à toi\n" + os.path.basename(f_))
        fill_list()
        rescan_bg("Affiche changée : %s" % it.get("title", ""))

    def reset_img():
        it = shown["it"]
        if it:
            perso_set(it, reset_img=True)
            fill_list()
            rescan_bg("Affiche automatique remise : %s" % it.get("title", ""))
            root.after(2500, select)

    button(prow, "Choisir l'affiche…", pick_img, "primary", side=None).pack(anchor="w")
    button(prow, "Affiche automatique", reset_img, "ghost", side=None).pack(anchor="w", pady=(6, 0))
    where_lbl = tk.Label(pinfo, text="", fg=DIM, bg=PANEL, font=(F, 9), justify="left", wraplength=380, anchor="w")
    where_lbl.pack(anchor="w", pady=(12, 0))

    def hide_toggle():
        it = shown["it"]
        if not it:
            return
        hid = server.cfg.setdefault("hidden_ids", {})
        if it.get("id") in hid:
            hid.pop(it["id"], None)
            msg = "Remis dans FLIXORA : %s" % it.get("title", "")
        else:
            if not messagebox.askyesno("FLIXORA Server", "Retirer « %s » de FLIXORA ?\n\nIl disparaît des téléphones, du site et du .exe.\n"
                                       "Le fichier n'est PAS supprimé : tu peux le remettre quand tu veux ici." % it.get("title", "")):
                return
            hid[it["id"]] = it.get("title", "")
            msg = "Retiré de FLIXORA : %s (fichier gardé)" % it.get("title", "")
        save_config(server.cfg)
        rescan_bg(msg)
        root.after(2500, fill_list)
        root.after(2700, select)
    hide_btn = button(prow, "Retirer de FLIXORA", hide_toggle, "danger", side=None)
    hide_btn.pack(anchor="w", pady=(6, 0))

    # ---- générique : régler à la main le début, la fin du générique de début et le début du générique de fin
    def fmt_t(x):
        x = int(max(0, x or 0))
        return "%d:%02d:%02d" % (x // 3600, x // 60 % 60, x % 60) if x >= 3600 else "%d:%02d" % (x // 60, x % 60)

    def open_credits():
        it = shown["it"]
        if not it or it.get("peer"):
            messagebox.showinfo("FLIXORA Server", "Choisis d'abord un titre de ce PC dans la liste.")
            return
        lib_ = server.library
        vids = []                                           # (nom affiché, id, chemin)
        if it.get("type") == "serie":
            for se in it.get("seasons") or []:
                for k_, e in enumerate(se.get("episodes") or []):
                    pth = lib_.media.get(e.get("id"))
                    if pth and os.path.isfile(pth):
                        vids.append(("%s · %s" % (se.get("name") or "Saison", e.get("title") or "Épisode %d" % (k_ + 1)), e["id"], pth, se.get("name")))
        else:
            for v_ in it.get("videos") or [{"id": it.get("id")}]:
                pth = lib_.media.get(v_.get("id"))
                if pth and os.path.isfile(pth):
                    vids.append((it.get("title", "Film"), v_.get("id"), pth, None))
        if not vids:
            messagebox.showinfo("FLIXORA Server", "Aucune vidéo de ce titre n'est sur ce PC.")
            return
        ff_ = lib_.ffmpeg
        fi = server.intros
        w = tk.Toplevel(root)
        w.title("Générique — " + it.get("title", ""))
        w.configure(bg=PANEL)
        w.geometry("780x800")
        st = {"i": 0, "dur": 0.0, "t": 0.0, "a": None, "b": None, "o": None, "noi": False, "img": None, "job": None, "seq": 0}
        top = tk.Frame(w, bg=PANEL)
        top.pack(fill="x", padx=18, pady=(14, 6))
        ep_var = tk.StringVar()
        if len(vids) > 1:
            tk.Label(top, text="Épisode", fg=DIM, bg=PANEL, font=(F, 10)).pack(side="left", padx=(0, 8))
            om = tk.OptionMenu(top, ep_var, *[v[0] for v in vids], command=lambda *_: load_vid([v[0] for v in vids].index(ep_var.get())))
            om.configure(bg=BG, fg=TXT, activebackground=PANEL2, activeforeground=TXT, highlightthickness=0, bd=0, font=(F, 10))
            om["menu"].configure(bg=BG, fg=TXT, font=(F, 10))
            om.pack(side="left", fill="x", expand=True)
        else:
            tk.Label(top, text=vids[0][0], fg=TXT, bg=PANEL, font=(FS, 12)).pack(side="left")
        pic = tk.Label(w, bg="black", width=640, height=360)
        pic.pack(padx=18, pady=(6, 4))
        t_lab = tk.Label(w, text="0:00", fg=TXT, bg=PANEL, font=(FS, 14))
        t_lab.pack()
        sc = tk.Scale(w, from_=0, to=100, orient="horizontal", resolution=0.5, showvalue=False, length=700,
                      bg=PANEL, fg=TXT, troughcolor=BG, highlightthickness=0, bd=0, sliderlength=18,
                      command=lambda v_: seek(float(v_), from_scale=True))
        sc.pack(padx=18)
        nav = tk.Frame(w, bg=PANEL)
        nav.pack(pady=(4, 8))
        for lab_, d_ in (("−30 s", -30), ("−5 s", -5), ("−1 s", -1), ("+1 s", 1), ("+5 s", 5), ("+30 s", 30)):
            button(nav, lab_, lambda d_=d_: seek(st["t"] + d_), "ghost")
        marks = tk.Label(w, text="", fg=TXT, bg=PANEL, font=(F, 10), justify="left", anchor="w", wraplength=730)
        marks.pack(fill="x", padx=18, pady=(4, 6))
        r1 = tk.Frame(w, bg=PANEL)
        r1.pack(fill="x", padx=18)
        r2 = tk.Frame(w, bg=PANEL)
        r2.pack(fill="x", padx=18, pady=(6, 0))
        all_var = tk.BooleanVar(value=False)
        r3 = tk.Frame(w, bg=PANEL)
        r3.pack(fill="x", padx=18, pady=(10, 0))

        def frame_at(t, seq):
            out = os.path.join(lib_.cache_dir, "apercu_generique.png")
            try:
                subprocess.run([ff_, "-y", "-v", "error", "-ss", "%.2f" % t, "-i", vids[st["i"]][2], "-frames:v", "1",
                                "-vf", "scale=640:360:force_original_aspect_ratio=decrease,pad=640:360:(ow-iw)/2:(oh-ih)/2", out],
                               timeout=20, creationflags=NO_WINDOW)
            except Exception:
                return

            def show():
                if seq != st["seq"]:
                    return
                try:
                    st["img"] = tk.PhotoImage(file=out)
                    pic.configure(image=st["img"], width=640, height=360)
                except Exception:
                    pass
            w.after(0, show)

        def seek(t, from_scale=False):
            t = max(0.0, min(st["dur"] or 0, t))
            st["t"] = t
            t_lab.configure(text=fmt_t(t) + "  /  " + fmt_t(st["dur"]))
            if not from_scale:
                sc.set(t)
            if st["job"]:
                w.after_cancel(st["job"])
            st["seq"] += 1
            sq = st["seq"]
            st["job"] = w.after(220, lambda: threading.Thread(target=frame_at, args=(t, sq), daemon=True).start())

        def refresh():
            a, b_, o_ = st["a"], st["b"], st["o"]
            txt = "Générique de début :  " + ("aucun" if st["noi"] else ("%s → %s" % (fmt_t(a), fmt_t(b_)) if a is not None and b_ is not None
                                                                        else ("début %s, choisis la fin" % fmt_t(a) if a is not None else "pas réglé")))
            txt += "\nGénérique de fin :  " + ("commence à %s" % fmt_t(o_) if o_ else "pas réglé")
            txt += "\n(Sur les téléphones, le site, le .exe et la télé : « Passer le générique » au début, « Épisode suivant » dès le générique de fin.)"
            marks.configure(text=txt)

        def load_vid(i):
            st["i"] = i
            ep_var.set(vids[i][0])
            pth = vids[i][2]
            st["dur"] = fi._dur(pth) or 0
            sc.configure(to=max(1, st["dur"]))
            iv, ov = fi.intro_of(pth), fi.outro_of(pth)
            m_ = fi.manual(pth) or {}
            st["noi"] = "i" in m_ and not m_["i"]
            st["a"], st["b"] = (iv[0], iv[1]) if iv else (None, None)
            st["o"] = ov
            refresh()
            seek(iv[0] if iv else 0)

        def set_a():
            st["a"], st["noi"] = st["t"], False
            if st["b"] is not None and st["b"] <= st["a"]:
                st["b"] = None
            refresh()

        def set_b():
            if st["a"] is None:
                st["a"] = 0.0
            if st["t"] <= st["a"]:
                messagebox.showinfo("FLIXORA Server", "La fin du générique doit être après son début.", parent=w)
                return
            st["b"], st["noi"] = st["t"], False
            refresh()

        def set_o():
            st["o"], st["oc"] = st["t"], False
            refresh()

        def no_intro():
            st["a"] = st["b"] = None
            st["noi"] = True
            refresh()

        def targets():
            if not all_var.get():
                return [vids[st["i"]]]
            sname = vids[st["i"]][3]
            return [v for v in vids if v[3] == sname]

        def save_marks():
            if not st["noi"] and st["a"] is not None and st["b"] is None:
                messagebox.showinfo("FLIXORA Server", "Choisis aussi la fin du générique de début.", parent=w)
                return
            intro_v = None if st["noi"] else ([round(st["a"], 1), round(st["b"], 1)] if st["a"] is not None else "keep")
            outro_v = round(st["o"], 1) if st["o"] else (None if st.get("oc") else "keep")
            n_ = 0
            for v in targets():
                fi.set_manual(v[2], intro=intro_v, outro=outro_v)
                n_ += 1
            rescan_bg("Générique réglé à la main : %s (%d vidéo%s)" % (it.get("title", ""), n_, "s" if n_ > 1 else ""))
            messagebox.showinfo("FLIXORA Server", "C'est enregistré (%d vidéo%s).\nÇa arrive chez tout le monde dans quelques secondes."
                                % (n_, "s" if n_ > 1 else ""), parent=w)

        def auto_marks():
            for v in targets():
                fi.set_manual(v[2], intro="auto", outro="auto")
            rescan_bg("Générique automatique remis : %s" % it.get("title", ""))
            load_vid(st["i"])

        button(r1, "Le générique commence ici", set_a, "primary")
        button(r1, "Le générique finit ici", set_b, "primary")
        button(r1, "Pas de générique au début", no_intro, "ghost")
        button(r2, "Le générique de fin commence ici", set_o, "primary")
        button(r2, "Enlever le générique de fin", lambda: (st.update(o=None, oc=True), refresh()), "ghost")
        tk.Checkbutton(r3, text="Pareil pour tous les épisodes de cette saison", variable=all_var, bg=PANEL, fg=TXT,
                       selectcolor=BG, activebackground=PANEL, activeforeground=TXT, font=(F, 10), bd=0,
                       highlightthickness=0).pack(side="left")
        r4 = tk.Frame(w, bg=PANEL)
        r4.pack(fill="x", padx=18, pady=(12, 14))
        button(r4, "Enregistrer", save_marks, "primary")
        button(r4, "Remettre l'automatique", auto_marks, "ghost")
        if len(vids) < 2 or it.get("type") != "serie":
            r3.pack_forget()
        load_vid(0)
    button(prow, "Générique (début et fin)…", open_credits, "secondary", side=None).pack(anchor="w", pady=(6, 0))
    if os.environ.get("FLX_TEST_CREDITS"):                 # test automatique uniquement
        def _t():
            fill_list()
            for k_, i_ in enumerate(shown["items"]):
                if os.environ["FLX_TEST_CREDITS"] in i_.get("title", ""):
                    lb.selection_set(k_); select(); open_credits(); break
        root.after(6000, _t)
    root.after(1500, fill_list)
    button(left, "Actualiser la liste", fill_list, "ghost", side=None).pack(fill="x", pady=(8, 0))
    if os.environ.get("FLX_TEST_PAGE"):                    # test automatique uniquement
        root.after(5000, lambda: show(os.environ["FLX_TEST_PAGE"]))

    p = page("set", "Paramètres", "Paramètres", "Démarrage et mises à jour.")
    if IS_WIN:
        b = section(p, "Démarrage")
        auto_var = tk.BooleanVar(value=os.path.isfile(startup_file()))
        tk.Checkbutton(b, text="Lancer FLIXORA Server au démarrage de Windows", variable=auto_var,
                       command=lambda: set_startup(auto_var.get()), bg=PANEL, fg=TXT, selectcolor=PANEL2,
                       activebackground=PANEL, activeforeground=TXT, font=(F, 10), bd=0, highlightthickness=0).pack(anchor="w")
    b = section(p, "Mises à jour", "Les mises à jour sont vérifiées toutes les 2 minutes et installées automatiquement (fichiers signés).")
    kv(b, "Version installée", text="1.0.%s" % BUILD)
    upd_state = kv(b, "État", text="À jour", color=OK)
    tk.Frame(b, bg=PANEL, height=8).pack()
    button(b, "Rechercher maintenant", lambda: look_for_update(once=True))

    # ---- fiches détaillées : acteurs, voix, réalisateur (TMDB facultatif, sinon TVmaze et Wikidata gratuits)
    b = section(p, "Fiches des films (acteurs et voix)", "Les fiches montrent le réalisateur, les acteurs et les voix avec leur photo. "
                "Ça marche tout seul, gratuitement (TVmaze pour les séries, Wikidata pour les films). Pour des fiches encore plus "
                "complètes et en français, tu peux coller ici une clé TMDB gratuite (themoviedb.org → Paramètres → API). Facultatif.")
    tm_row = tk.Frame(b, bg=PANEL)
    tm_row.pack(fill="x", pady=(6, 2))
    tm_var = tk.StringVar(value=server.cfg.get("tmdb_key") or "")
    tk.Entry(tm_row, textvariable=tm_var, show="•", width=46, bg=BG, fg=TXT, insertbackground=TXT, relief="flat",
             font=(F, 10)).pack(side="left", ipady=5, padx=(0, 10))

    def tm_save():
        server.cfg["tmdb_key"] = tm_var.get().strip()
        save_config(server.cfg)
        try:
            cr = getattr(server, "credits_", None)
            if cr is not None:
                with cr.lock:
                    cr._db = {}
                    cr._save()
        except Exception:
            pass
        messagebox.showinfo("FLIXORA", "C'est noté. Les fiches vont se remettre à jour." if tm_var.get().strip() else "Clé enlevée : les fiches utilisent TVmaze et Wikidata.")
    button(tm_row, "Enregistrer", tm_save)

    # ---- curseur : toi seul choisis le curseur de tout le monde sur FLIXORA Web et FLIXORA.exe
    b = section(p, "Curseur", "Choisis l'image du curseur de souris pour tous ceux qui regardent sur FLIXORA Web et "
                "FLIXORA.exe. Une image PNG avec un fond transparent rend le mieux. Ça change chez eux la prochaine fois "
                "qu'ils ouvrent FLIXORA.")
    cur_row = tk.Frame(b, bg=PANEL)
    cur_row.pack(fill="x", pady=(6, 4))
    cur_prev = tk.Label(cur_row, bg=BG, width=8, height=4, text="", fg=DIM, font=(F, 9))
    cur_prev.pack(side="left", padx=(0, 14))
    cur_info = tk.Label(cur_row, text="", fg=DIM, bg=PANEL, font=(F, 10), anchor="w", justify="left")
    cur_info.pack(side="left", fill="x", expand=True)
    size_var = tk.StringVar(value=str(server.cfg.get("cursor_size") or 32))
    hot_var = tk.StringVar(value=server.cfg.get("cursor_hot") or "tl")

    def cur_show():
        if server.cfg.get("cursor_v") and os.path.isfile(CURSOR_FILE):
            try:
                im = tk.PhotoImage(file=CURSOR_FILE)
                cur_prev.configure(image=im, text="", width=64, height=64)
                cur_prev.image = im
            except Exception:
                cur_prev.configure(image="", text="(image)")
            cur_info.configure(text="Curseur personnalisé activé (%s px, %s)." % (
                server.cfg.get("cursor_size") or 32, {"c": "pointe au centre", "f": "pointe du fichier .cur"}.get(server.cfg.get("cursor_hot"), "pointe en haut à gauche")), fg=OK)
        else:
            cur_prev.configure(image="", text="normal", width=8, height=4)
            cur_prev.image = None
            cur_info.configure(text="Curseur normal de Windows.", fg=DIM)

    def cur_apply(src=None):
        sz = int(size_var.get() or 32)
        src = src or (server.cfg.get("cursor_src") if server.cfg.get("cursor_src") and os.path.isfile(server.cfg.get("cursor_src")) else None)
        if src:
            r_ = cursor_make(src, sz)
            if not r_:
                messagebox.showerror("FLIXORA", "Cette image n'a pas pu être utilisée comme curseur.")
                return
            if isinstance(r_, tuple):                 # un vrai curseur Windows : on garde sa pointe
                server.cfg["cursor_hxy"] = list(r_)
                if src != server.cfg.get("cursor_src"):
                    hot_var.set("f")
            server.cfg["cursor_src"] = src
        if not os.path.isfile(CURSOR_FILE):
            return
        server.cfg["cursor_v"] = int(time.time())
        server.cfg["cursor_size"] = sz
        server.cfg["cursor_hot"] = hot_var.get()
        save_config(server.cfg)
        cur_show()

    def cur_pick():
        f_ = filedialog.askopenfilename(title="Choisir l'image du curseur",
                                        filetypes=[("Images", "*.png *.gif *.webp *.jpg *.jpeg *.ico *.cur *.bmp"), ("Tous", "*.*")])
        if f_:
            cur_apply(f_)

    def cur_off():
        server.cfg.pop("cursor_v", None)
        save_config(server.cfg)
        cur_show()

    opt = tk.Frame(b, bg=PANEL)
    opt.pack(fill="x", pady=(4, 6))
    tk.Label(opt, text="Taille", fg=DIM, bg=PANEL, font=(F, 10)).pack(side="left", padx=(0, 8))
    for lab_, val_ in (("Petit", "32"), ("Moyen", "48"), ("Grand", "64")):
        tk.Radiobutton(opt, text=lab_, value=val_, variable=size_var, command=lambda: cur_apply(), bg=PANEL, fg=TXT,
                       selectcolor=PANEL2, activebackground=PANEL, activeforeground=TXT, font=(F, 10), bd=0,
                       highlightthickness=0).pack(side="left", padx=(0, 6))
    tk.Label(opt, text="   La pointe", fg=DIM, bg=PANEL, font=(F, 10)).pack(side="left", padx=(10, 8))
    for lab_, val_ in (("en haut à gauche", "tl"), ("au centre", "c"), ("celle du fichier .cur", "f")):
        tk.Radiobutton(opt, text=lab_, value=val_, variable=hot_var, command=lambda: cur_apply(), bg=PANEL, fg=TXT,
                       selectcolor=PANEL2, activebackground=PANEL, activeforeground=TXT, font=(F, 10), bd=0,
                       highlightthickness=0).pack(side="left", padx=(0, 6))
    br_ = tk.Frame(b, bg=PANEL)
    br_.pack(fill="x")
    button(br_, "Choisir une image…", cur_pick, kind="primary")
    button(br_, "Remettre le curseur normal", cur_off)
    cur_show()

    # ---- bot Discord : panneau dans ton salon, demandes d'accès que tu acceptes en privé, annonces des nouveautés
    b = section(p, "Bot Discord",
                "Ton bot FLIXORA sur ton serveur Discord : dans le salon choisi, un panneau « Demander l'accès / Nouveautés / "
                "Chercher / Mieux notés ». Les demandes t'arrivent en message privé (toi seul acceptes), le code est envoyé "
                "tout seul à la personne. Les nouveaux films et séries sont annoncés dans le salon.")
    steps = ("1. discord.com/developers → New Application → Bot → Reset Token → copie le jeton ici.",
             "2. Discord : Paramètres → Avancés → Mode développeur. Clic droit sur ton salon → Copier l'identifiant.",
             "3. Enregistre, puis « Inviter le bot sur mon serveur ».")
    for st_ in steps:
        tk.Label(b, text=st_, fg=DIM, bg=PANEL, font=(F, 9), anchor="w", justify="left", wraplength=700).pack(anchor="w")
    bcfg = server.cfg.get("discord_bot") or {}
    tok_var = tk.StringVar(value=bcfg.get("token", ""))
    sal_var = tk.StringVar(value=bcfg.get("salon", ""))
    for lab, var, hide in (("Jeton du bot", tok_var, True), ("Identifiant du salon", sal_var, False)):
        r_ = tk.Frame(b, bg=PANEL)
        r_.pack(fill="x", pady=(8, 0))
        tk.Label(r_, text=lab, fg=DIM, bg=PANEL, font=(F, 10), width=22, anchor="w").pack(side="left")
        tk.Entry(r_, textvariable=var, show="•" if hide else "", bg=BG, fg=TXT, insertbackground=TXT, relief="flat",
                 highlightthickness=0, bd=0, font=(MONO, 10)).pack(side="left", fill="x", expand=True, ipady=6, ipadx=6)
    cloud_var = tk.BooleanVar(value=server.bot.cloud())

    def cloud_toggle():
        server.cfg.setdefault("discord_bot", {})["cloud"] = bool(cloud_var.get())
        save_config(server.cfg)
        log_queue.put(time.strftime("%H:%M:%S  ") + ("Bot Discord : mode cloud (Vercel) activé" if cloud_var.get() else "Bot Discord : mode PC"))
    tk.Checkbutton(b, text="Bot 24 h/24 sur Vercel (le PC envoie seulement le catalogue, les annonces et « en train de regarder »)",
                   variable=cloud_var, command=cloud_toggle, bg=PANEL, fg=TXT, selectcolor=BG, activebackground=PANEL,
                   activeforeground=TXT, font=(F, 10), bd=0, highlightthickness=0).pack(anchor="w", pady=(10, 0))
    srow = tk.Frame(b, bg=PANEL)
    srow.pack(fill="x", pady=(6, 0))
    tk.Label(srow, text="Secret du bot (FLIXORA_SECRET sur Vercel)", fg=DIM, bg=PANEL, font=(F, 10), width=34, anchor="w").pack(side="left")
    sec_lbl = tk.Label(srow, text="••••••••••••", fg=TXT, bg=BG, font=(MONO, 10), padx=8, pady=5)
    sec_lbl.pack(side="left")

    def copy_secret():
        root.clipboard_clear()
        root.clipboard_append(server.bot.secret())
        log_queue.put(time.strftime("%H:%M:%S  ") + "Secret du bot copié : colle-le dans Vercel (FLIXORA_SECRET)")
    button(srow, "Copier", copy_secret, "ghost", padx=(8, 0))
    bot_state = kv(b, "État", text=server.bot.state if getattr(server, "bot", None) else "Arrêté")
    rowb = tk.Frame(b, bg=PANEL)
    rowb.pack(fill="x", pady=(10, 0))

    def bot_save():
        t_, c_ = tok_var.get().strip(), re.sub(r"[^0-9]", "", sal_var.get())
        cur = server.cfg.setdefault("discord_bot", {})
        if cur.get("salon") != c_:
            cur.pop("panel", None)              # nouveau salon : nouveau panneau
        cur.update({"token": t_, "salon": c_})
        save_config(server.cfg)
        server.bot.restart() if t_ else server.bot.stop()
        log_queue.put(time.strftime("%H:%M:%S  ") + ("Bot Discord : démarrage…" if t_ else "Bot Discord arrêté"))

    def bot_invite():
        u = server.bot.invite_url()
        if not u:
            log_queue.put(time.strftime("%H:%M:%S  ") + "Bot Discord : mets d'abord le jeton et enregistre")
            return
        import webbrowser
        webbrowser.open(u)
    button(rowb, "Enregistrer et démarrer", bot_save, "primary")
    button(rowb, "Inviter le bot sur mon serveur", bot_invite)
    button(rowb, "Arrêter", lambda: (server.bot.stop(), log_queue.put(time.strftime("%H:%M:%S  ") + "Bot Discord arrêté")), "ghost")

    def bot_tick():
        try:
            bot_state.config(text=server.bot.state, fg=OK if server.bot.state.startswith("En ligne") else (DIM if server.bot.state == "Arrêté" else WARN))
        except Exception:
            pass
        root.after(3000, bot_tick)
    root.after(3000, bot_tick)

    # ------------------------------------------------------------------ mises à jour
    upd_info = {}

    def do_update():
        if not upd_info:
            return
        upd_var.set("Téléchargement de la mise à jour…")

        def run():
            try:
                apply_update(upd_info["code"], upd_info["sig"])
                log_queue.put(time.strftime("%H:%M:%S  ") + "Mise à jour installée, redémarrage…")
                restart_queue.put(True)
            except Exception as e:
                log_queue.put(time.strftime("%H:%M:%S  ") + "Mise à jour impossible : %s" % e)
                upd_var.set("Mise à jour impossible : %s" % str(e)[:80])
        threading.Thread(target=run, daemon=True).start()

    def auto_update():
        waited = time.time() - auto_update.__dict__.setdefault("since", time.time())
        watching = time.time() - getattr(server, "last_stream", 0) < 180       # quelqu'un regarde un film
        if server.sending or (server.upscaler and server.upscaler.jobs and waited < 15 * 60) \
                or (watching and waited < 4 * 3600):
            root.after(60 * 1000, auto_update)
            return
        auto_update.since = time.time()
        do_update()
    button(upd_frame, "Mettre à jour", do_update, "primary", side="right", padx=(0, 10))

    def look_for_update(once=False):
        def run():
            try:
                r = check_update()
            except Exception:
                r = None
            if r:
                upd_info.update({"build": r[0], "code": r[1], "sig": r[2]})
                update_queue.put(r[0])
            elif once:
                log_queue.put(time.strftime("%H:%M:%S  ") + "✓ FLIXORA Server est à jour")
        threading.Thread(target=run, daemon=True).start()
        if not once:
            root.after(2 * 60 * 1000, look_for_update)

    # ------------------------------------------------------------------ demande de liaison
    def ask_pair(req, name, ip):
        root.deiconify()
        root.lift()
        win = tk.Toplevel(root)
        win.title("FLIXORA Server")
        win.configure(bg=PANEL)
        win.resizable(False, False)
        win.attributes("-topmost", True)
        tk.Label(win, text="Nouvelle demande de connexion", fg=TXT, bg=PANEL, font=(FS, 14)).pack(anchor="w", padx=28, pady=(24, 4))
        tk.Label(win, text="Un appareil veut accéder à ta bibliothèque.", fg=DIM, bg=PANEL, font=(F, 10)).pack(anchor="w", padx=28)
        card = tk.Frame(win, bg=PANEL2)
        card.pack(fill="x", padx=28, pady=16)
        tk.Label(card, text=name, fg=TXT, bg=PANEL2, font=(FS, 11)).pack(anchor="w", padx=14, pady=(10, 0))
        tk.Label(card, text=ip, fg=DIM, bg=PANEL2, font=(MONO, 9)).pack(anchor="w", padx=14, pady=(0, 10))
        bf = tk.Frame(win, bg=PANEL)
        bf.pack(fill="x", padx=28, pady=(0, 22))

        def answer(ok):
            server.answer_pair(req, ok)
            win.destroy()
            if ok:
                root.after(1500, refresh_devices)
        button(bf, "Refuser", lambda: answer(False), side="right", padx=(8, 0))
        button(bf, "Accepter", lambda: answer(True), "primary", side="right", padx=(8, 0))
        win.protocol("WM_DELETE_WINDOW", lambda: answer(False))

        def watch():
            # acceptée ou refusée sur le téléphone : la fenêtre du PC se ferme toute seule
            if not win.winfo_exists():
                return
            if server.pairs.get(req, {}).get("state") != "wait":
                win.destroy()
                root.after(1500, refresh_devices)
                return
            win.after(700, watch)
        win.after(700, watch)
        win.update_idletasks()
        x = root.winfo_x() + (root.winfo_width() - win.winfo_width()) // 2
        y = root.winfo_y() + 160
        win.geometry("420x250+%d+%d" % (max(0, x), max(0, y)))
        win.focus_force()
        root.bell()

    # ------------------------------------------------------------------ rafraîchissement
    def tick():
        try:
            tick_body()
        except Exception as e:
            log_queue.put(time.strftime("%H:%M:%S  ") + "Tableau de bord : %s" % str(e)[:80])
        root.after(2000, tick)

    def tick_body():
        now = time.time()
        dt = max(now - net_state["t"], .5)
        rate = (server.tx_bytes - net_state["tx"]) * 8 / dt / 1e6
        net_state.update(tx=server.tx_bytes, t=now)
        rates.pop(0); rates.append(rate)
        rate_var.set("%.1f Mb/s" % rate)
        peak_var.set("%.1f Mb/s" % max(rates))
        total_var.set(fmt_size(server.tx_bytes))
        up_var.set(fmt_dur(now - server.started))
        draw_graph()
        refresh_live()
        if int(now) % 20 < 2:
            refresh_disk()
        if int(now) % 10 < 2:
            refresh_guests()
            refresh_funnel()
        lan_var.set("%s:%d" % (local_ip(), PORT))
        if server.sending:
            dev_var.set("Envoi en cours vers un téléphone (%d fichier%s)" % (len(server.sending), "s" if len(server.sending) > 1 else ""))
            dev_lbl.config(fg=OK)
        elif server.phones:
            name, v = max(list(server.phones.items()), key=lambda kv_: kv_[1][0])
            dev_var.set("%s  ·  %s" % (name, ago(v[0])))
            dev_lbl.config(fg=OK if time.time() - v[0] < 900 else TXT)
        else:
            dev_var.set("Aucun appareil pour l'instant")
            dev_lbl.config(fg=MUTED)
        if int(time.time()) % 10 < 2:
            refresh_devices()
        if len(server.accounts) != getattr(tick, "n", -1) or int(time.time()) % 30 < 2:
            tick.n = len(server.accounts)
            refresh_accounts()

    def write_log(widget, line, tag, keep=None):
        widget.config(state="normal")
        widget.insert("end", line + "\n", tag)
        if keep:
            n = int(widget.index("end-1c").split(".")[0])
            if n > keep:
                widget.delete("1.0", "%d.0" % (n - keep))
        widget.see("end")
        widget.config(state="disabled")

    def pump():
        while not update_queue.empty():
            bnum = update_queue.get()
            upd_var.set("Nouvelle version 1.0.%d : installation automatique…" % bnum)
            upd_state.config(text="Version 1.0.%d disponible" % bnum, fg=WARN)
            if not upd_frame.winfo_ismapped():
                upd_frame.pack(fill="x", padx=34, pady=(14, 0), before=head_anchor)
            auto_update()
        if not restart_queue.empty():
            restart_queue.get()
            try:
                server.httpd.shutdown()
                server.httpd.server_close()
            except Exception:
                pass
            restart_program()
            root.destroy()
            os._exit(0)
        while not folder_queue.empty():
            folder_queue.get()
            root.attributes("-topmost", True)
            d = filedialog.askdirectory(parent=root, title="Dossier des vidéos améliorées",
                                        initialdir=server.cfg.get("enhance_out") or server.cfg["folder"])
            root.attributes("-topmost", False)
            if d:
                server.cfg["enhance_out"] = os.path.normpath(d)
                save_config(server.cfg)
        while not pair_queue.empty():
            ask_pair(*pair_queue.get())
        while not log_queue.empty():
            line = log_queue.get()
            low = line.lower()
            tag = "ok" if "✓" in line else "err" if any(w in low for w in ("impossible", "erreur", "refus", "introuvable")) else ""
            write_log(log, line, tag)
            write_log(mini_log, line, tag, keep=8)
        root.after(300, pump)

    show("home")
    try:
        server.start()
        server.event("FLIXORA Server démarré sur le port %d" % PORT)
    except OSError as e:
        status_lbl.config(text="●  Serveur arrêté", fg=ERR)
        server.event("Impossible de démarrer : %s (FLIXORA est peut-être déjà ouvert)" % e)
    refresh_devices()
    root.after(800, refresh_disk)
    refresh_guests()
    root.after(1000, refresh_lib)
    tick()
    pump()
    root.after(3000, look_for_update)
    root.after(2500, make_app_shortcuts)
    root.mainloop()


if __name__ == "__main__":
    if "--attendre" in sys.argv:
        time.sleep(2.5)   # laisse l'ancienne version se fermer
    if "--app" in sys.argv and server_running():
        sys.exit(0)                # FLIXORA PC tourne déjà
    if "--sans-fenetre" in sys.argv:
        # mode serveur en ligne (Oracle Cloud…) : pas de fenêtre, tourne 24 h/24, se met à jour tout seul
        srv = FlixoraServer()
        srv.start()
        srv.event("FLIXORA Server prêt (sans fenêtre) — version %d — dossier %s" % (BUILD, srv.cfg["folder"]))
        since = 0.0
        while True:
            time.sleep(5 * 60)                       # vérifie toutes les 5 minutes
            try:
                up = check_update()
            except Exception:
                up = None
            if not up:
                since = 0.0
                continue
            since = since or time.time()
            waited = time.time() - since
            watching = time.time() - getattr(srv, "last_stream", 0) < 180
            # on attend que personne ne regarde (au plus 4 h), pour ne couper le film de personne
            if (srv.sending or watching) and waited < 4 * 3600:
                continue
            try:
                apply_update(up[1], up[2])
                srv.event("Mise à jour %d installée : redémarrage…" % up[0])
            except Exception as e:
                srv.event("Mise à jour refusée : %s" % str(e)[:100])
                continue
            try:
                cf_stop()
            except Exception:
                pass
            os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), "--sans-fenetre"])
    else:
        try:
            run_gui()
        except Exception:
            # le serveur n'arrive pas à démarrer : on ne reste pas bloqué
            import traceback
            err = traceback.format_exc()
            here = os.path.dirname(os.path.abspath(__file__))
            try:
                with open(os.path.join(here, "flixora_erreur.txt"), "a", encoding="utf-8") as f:
                    f.write("\n=== %s — version %d ===\n%s" % (time.strftime("%d/%m/%Y %H:%M"), BUILD, err))
            except Exception:
                pass
            fixed = False
            try:
                up = check_update()                       # 1) une version corrigée existe déjà ?
                if up:
                    apply_update(up[1], up[2])
                    fixed = True
            except Exception:
                pass
            ancien = os.path.abspath(__file__) + ".ancien"
            if not fixed and "--secours" not in sys.argv and os.path.isfile(ancien):
                try:                                      # 2) sinon : on revient à la version d'avant
                    with open(os.path.join(here, "flixora_version_cassee.txt"), "w") as f:
                        f.write(str(BUILD))
                    shutil.copy2(ancien, os.path.abspath(__file__))
                    fixed = True
                except Exception:
                    pass
            if fixed:
                exe = sys.executable
                if IS_WIN and exe.lower().endswith("python.exe"):
                    exe = exe[:-10] + "pythonw.exe"
                subprocess.Popen([exe, os.path.abspath(__file__), "--attendre", "--secours"], creationflags=NO_WINDOW)
                sys.exit(0)
            try:
                import tkinter
                import tkinter.messagebox as mb
                r = tkinter.Tk()
                r.withdraw()
                mb.showerror("FLIXORA Server", "FLIXORA Server n'arrive pas à démarrer.\n\n" + err.strip().splitlines()[-1]
                             + "\n\nLe détail est dans flixora_erreur.txt, à côté du programme.")
            except Exception:
                pass
