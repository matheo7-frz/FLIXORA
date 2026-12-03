# -*- coding: utf-8 -*-
"""
FLIXORA — serveur du PC (fait par math_0235)

- Lit le dossier « Mettez vos vidéos » : chaque vidéo posée directement = un film,
  chaque sous-dossier = une série (ses vidéos = les épisodes, ses sous-dossiers = les saisons).
- Envoie les vidéos au site / à l'APK (avec avance rapide, reprise…).
- Ouvre un tunnel Cloudflare gratuit pour que tout le monde puisse regarder, même de loin,
  et envoie l'adresse au site Vercel automatiquement.

Aucun module à installer : juste Python 3.
"""
import base64, json, mimetypes, os, re, secrets, shutil, socket, subprocess, sys, threading, time
import urllib.request, urllib.error, webbrowser, zipfile, io

VERSION = "2.0.0"   # remplacée par la version de web/version.json si elle existe
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import unquote, urlparse

ICI = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.normpath(os.path.join(ICI, "..", "web"))
CACHE = os.path.join(ICI, ".flixora-cache")
CONFIG = os.path.join(ICI, "config.json")

EXT_VIDEO = {".mp4", ".m4v", ".webm", ".mov", ".mkv", ".mp3", ".m4a", ".ogg", ".wav"}
EXT_IMAGE = [".jpg", ".jpeg", ".png", ".webp"]
NOMS_AFFICHE = ["affiche", "poster", "cover", "folder", "image"]

# ---------------------------------------------------------------- configuration
def charger_config():
    defaut = {
        "site": "https://flixora-math0235.vercel.app",
        "depot": "matheo7-frz/FLIXORA",
        "mises_a_jour": True,
        "cle": secrets.token_urlsafe(24),
        "port": 8787,
        "dossier": "Mettez vos vidéos",
        "tunnel": True,
    }
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8") as f:
            defaut.update(json.load(f))
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(defaut, f, indent=2, ensure_ascii=False)
    return defaut

try:
    with open(os.path.join(WEB, "version.json"), encoding="utf-8") as _f:
        VERSION = json.load(_f).get("pc", VERSION)
except Exception:
    pass

CFG = charger_config()
DOSSIER = CFG["dossier"] if os.path.isabs(CFG["dossier"]) else os.path.join(ICI, CFG["dossier"])
os.makedirs(DOSSIER, exist_ok=True)
os.makedirs(CACHE, exist_ok=True)
FFMPEG = shutil.which("ffmpeg")

def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)

# ---------------------------------------------------------------- catalogue
def vers_id(rel):
    return base64.urlsafe_b64encode(rel.replace("\\", "/").encode("utf-8")).decode().rstrip("=")

def depuis_id(i):
    try:
        rel = base64.urlsafe_b64decode(i + "=" * (-len(i) % 4)).decode("utf-8")
    except Exception:
        return None
    chemin = os.path.normpath(os.path.join(DOSSIER, rel))
    # Sécurité : interdit de sortir du dossier des vidéos
    if os.path.commonpath([chemin, os.path.normpath(DOSSIER)]) != os.path.normpath(DOSSIER):
        return None
    return chemin if os.path.isfile(chemin) else None

def tri_naturel(s):
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]

def joli_titre(nom):
    t = os.path.splitext(nom)[0]
    t = re.sub(r"[._]+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:1].upper() + t[1:] if t else nom

def titre_episode(nom, n):
    t = joli_titre(nom)
    m = re.match(r"^(?:s\d+\s*)?(?:e|ep|épisode|episode)?\s*0*(\d+)\s*[-:]?\s*(.*)$", t, re.I)
    if m and m.group(2):
        return f"Épisode {int(m.group(1))} : {m.group(2)}"
    if m:
        return f"Épisode {int(m.group(1))}"
    return t

def est_video(nom):
    return os.path.splitext(nom)[1].lower() in EXT_VIDEO and not nom.startswith(".")

def chercher_image(dossier, base=None):
    noms = [base] if base else NOMS_AFFICHE
    for n in noms:
        for e in EXT_IMAGE:
            p = os.path.join(dossier, n + e)
            if os.path.isfile(p):
                return p
    return None

def lire_txt(p):
    try:
        with open(p, encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""

miniatures_en_cours = set()
verrou_mini = threading.Lock()

def miniature(chemin_video):
    """Image tirée de la vidéo avec ffmpeg (si installé), faite en arrière-plan."""
    if not FFMPEG or os.path.splitext(chemin_video)[1].lower() in {".mp3", ".m4a", ".ogg", ".wav"}:
        return None
    st = os.stat(chemin_video)
    nom = vers_id(os.path.relpath(chemin_video, DOSSIER))[:80] + f"_{int(st.st_mtime)}.jpg"
    sortie = os.path.join(CACHE, nom)
    if os.path.isfile(sortie):
        return sortie
    with verrou_mini:
        if sortie in miniatures_en_cours:
            return None
        miniatures_en_cours.add(sortie)

    def faire():
        try:
            for pos in ("00:02:00", "00:00:20", "00:00:02"):
                subprocess.run([FFMPEG, "-y", "-loglevel", "error", "-ss", pos, "-i", chemin_video,
                                "-frames:v", "1", "-vf", "scale=640:-2", "-q:v", "4", sortie],
                               timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                if os.path.isfile(sortie) and os.path.getsize(sortie) > 0:
                    break
        except Exception:
            pass
        finally:
            with verrou_mini:
                miniatures_en_cours.discard(sortie)
    threading.Thread(target=faire, daemon=True).start()
    return None

def lien_image(chemin):
    if not chemin:
        return None
    if chemin.startswith(CACHE):
        return "/cache/" + os.path.basename(chemin)
    return "/image/" + vers_id(os.path.relpath(chemin, DOSSIER))

def construire_catalogue():
    elements = []
    for nom in sorted(os.listdir(DOSSIER), key=tri_naturel):
        p = os.path.join(DOSSIER, nom)
        if nom.startswith("."):
            continue
        if os.path.isfile(p) and est_video(nom):
            base = os.path.splitext(nom)[0]
            img = chercher_image(DOSSIER, base) or miniature(p)
            rel = os.path.relpath(p, DOSSIER)
            elements.append({
                "id": vers_id(rel), "type": "film", "titre": joli_titre(nom),
                "description": lire_txt(os.path.join(DOSSIER, base + ".txt")),
                "affiche": lien_image(img), "ajoute": int(os.path.getmtime(p)),
                "video": "/video/" + vers_id(rel),
            })
        elif os.path.isdir(p):
            saisons = {}
            for racine, dossiers, fichiers in os.walk(p):
                dossiers[:] = sorted([d for d in dossiers if not d.startswith(".")], key=tri_naturel)
                for f in fichiers:
                    if est_video(f):
                        sous = os.path.relpath(racine, p)
                        nom_saison = "Saison 1" if sous == "." else joli_titre(sous.split(os.sep)[0])
                        saisons.setdefault(nom_saison, []).append(os.path.join(racine, f))
            if not saisons:
                continue
            liste_saisons, plus_recent, premiere = [], 0, None
            for ns in sorted(saisons, key=tri_naturel):
                eps = []
                for n, chemin in enumerate(sorted(saisons[ns], key=lambda x: tri_naturel(os.path.basename(x))), 1):
                    rel = os.path.relpath(chemin, DOSSIER)
                    plus_recent = max(plus_recent, int(os.path.getmtime(chemin)))
                    premiere = premiere or chemin
                    img = chercher_image(os.path.dirname(chemin), os.path.splitext(os.path.basename(chemin))[0]) or miniature(chemin)
                    eps.append({"id": vers_id(rel), "titre": titre_episode(os.path.basename(chemin), n),
                                "video": "/video/" + vers_id(rel), "miniature": lien_image(img)})
                liste_saisons.append({"nom": ns, "episodes": eps})
            affiche = chercher_image(p) or (miniature(premiere) if premiere else None)
            elements.append({
                "id": vers_id(os.path.relpath(p, DOSSIER) + "/"), "type": "serie", "titre": joli_titre(nom),
                "description": lire_txt(os.path.join(p, "description.txt")),
                "affiche": lien_image(affiche), "ajoute": plus_recent, "saisons": liste_saisons,
            })
    return {"nom": "FLIXORA", "maj": int(time.time()), "elements": elements}

cache_catalogue = {"t": 0, "data": None}
def catalogue():
    if time.time() - cache_catalogue["t"] > 5:
        cache_catalogue["data"] = construire_catalogue()
        cache_catalogue["t"] = time.time()
    return cache_catalogue["data"]

# ---------------------------------------------------------------- serveur web
mimetypes.add_type("video/mp4", ".m4v")
mimetypes.add_type("video/webm", ".webm")
mimetypes.add_type("video/x-matroska", ".mkv")
mimetypes.add_type("application/manifest+json", ".webmanifest")

class Flixora(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "Flixora"

    def log_message(self, *a):
        pass

    def entetes_cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Range, Content-Type")
        self.send_header("Access-Control-Expose-Headers", "Content-Range, Content-Length, Accept-Ranges")

    def do_OPTIONS(self):
        self.send_response(204); self.entetes_cors()
        self.send_header("Content-Length", "0"); self.end_headers()

    def json(self, obj, code=200):
        corps = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code); self.entetes_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(corps))); self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corps)

    def erreur(self, code, msg="Introuvable"):
        self.json({"erreur": msg}, code)

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        chemin = unquote(urlparse(self.path).path)
        try:
            if chemin == "/api/catalogue":
                return self.json(catalogue())
            if chemin == "/api/serveur":
                return self.json({"url": None})
            if chemin.startswith("/video/"):
                f = depuis_id(chemin[7:])
                return self.fichier(f) if f else self.erreur(404)
            if chemin.startswith("/image/"):
                f = depuis_id(chemin[7:])
                return self.fichier(f, cache=True) if f else self.erreur(404)
            if chemin.startswith("/cache/"):
                f = os.path.join(CACHE, os.path.basename(chemin))
                return self.fichier(f, cache=True) if os.path.isfile(f) else self.erreur(404)
            # le site lui-même (pratique à la maison : http://localhost:8787)
            rel = "index.html" if chemin in ("/", "") else chemin.lstrip("/")
            f = os.path.normpath(os.path.join(WEB, rel))
            if f.startswith(WEB) and os.path.isfile(f):
                return self.fichier(f)
            return self.erreur(404)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def fichier(self, f, cache=False):
        taille = os.path.getsize(f)
        type_ = mimetypes.guess_type(f)[0] or "application/octet-stream"
        debut, fin = 0, taille - 1
        plage = self.headers.get("Range")
        m = re.match(r"bytes=(\d*)-(\d*)", plage or "")
        if m and taille:
            if m.group(1):
                debut = int(m.group(1))
                if m.group(2):
                    fin = min(int(m.group(2)), taille - 1)
            elif m.group(2):
                debut = max(0, taille - int(m.group(2)))
            if debut > fin:
                self.send_response(416); self.entetes_cors()
                self.send_header("Content-Range", f"bytes */{taille}")
                self.send_header("Content-Length", "0"); self.end_headers(); return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {debut}-{fin}/{taille}")
        else:
            self.send_response(200)
        longueur = fin - debut + 1 if taille else 0
        self.entetes_cors()
        self.send_header("Content-Type", type_)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(longueur))
        self.send_header("Cache-Control", "public, max-age=86400" if cache else "no-cache")
        self.end_headers()
        if self.command == "HEAD" or not longueur:
            return
        with open(f, "rb") as fh:
            fh.seek(debut)
            reste = longueur
            while reste > 0:
                bloc = fh.read(min(1024 * 512, reste))
                if not bloc:
                    break
                self.wfile.write(bloc)
                reste -= len(bloc)

class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

# ---------------------------------------------------------------- tunnel public
CLOUDFLARED = os.path.join(ICI, "cloudflared.exe" if os.name == "nt" else "cloudflared")
URL_CLOUDFLARED = ("https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
                   if os.name == "nt" else
                   "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64")
adresse_publique = {"url": None}
processus_tunnel = {"p": None}

def installer_cloudflared():
    trouve = shutil.which("cloudflared")
    if trouve:
        return trouve
    if not os.path.isfile(CLOUDFLARED):
        log("Téléchargement de Cloudflare Tunnel (une seule fois)…")
        urllib.request.urlretrieve(URL_CLOUDFLARED, CLOUDFLARED + ".part")
        os.replace(CLOUDFLARED + ".part", CLOUDFLARED)
        if os.name != "nt":
            os.chmod(CLOUDFLARED, 0o755)
    return CLOUDFLARED

def publier(url):
    """Envoie l'adresse publique au site Vercel pour que le site et l'APK la trouvent."""
    try:
        corps = json.dumps({"url": url, "cle": CFG["cle"]}).encode()
        req = urllib.request.Request(CFG["site"].rstrip("/") + "/api/serveur", data=corps,
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=15) as r:
            rep = json.loads(r.read() or b"{}")
        if rep.get("ok"):
            return True
        log("Le site Vercel a refusé l'adresse :", rep)
    except urllib.error.HTTPError as e:
        if e.code == 401:
            log("⚠ Mauvaise clé : mets la clé de CLE-POUR-VERCEL.txt dans Vercel (FLIXORA_CLE) puis redéploie.")
        else:
            log("⚠ Impossible de prévenir le site Vercel :", e)
    except Exception as e:
        log("⚠ Impossible de prévenir le site Vercel :", e)
    return False

def tunnel(port):
    while True:
        try:
            exe = installer_cloudflared()
            proc = subprocess.Popen([exe, "tunnel", "--no-autoupdate", "--url", f"http://localhost:{port}"],
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                                    encoding="utf-8", errors="replace",
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            processus_tunnel["p"] = proc
            for ligne in proc.stdout:
                m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", ligne)
                if m and m.group(0) != adresse_publique["url"]:
                    adresse_publique["url"] = m.group(0)
                    time.sleep(4)  # le temps que l'adresse soit active
                    ok = publier(m.group(0))
                    log("🌍 Flixora est en ligne pour tout le monde :", CFG["site"])
                    log("   (adresse directe du PC :", m.group(0) + ")")
                    if not ok:
                        lien = CFG["site"].rstrip("/") + "/?serveur=" + m.group(0)
                        log("   Lien à partager en attendant :", lien)
            proc.wait()
        except Exception as e:
            log("Tunnel coupé :", e)
        adresse_publique["url"] = None
        log("Tunnel coupé, nouvel essai dans 10 secondes…")
        time.sleep(10)

def republier():
    # renvoie l'adresse toutes les 10 minutes (au cas où Vercel l'aurait perdue)
    while True:
        time.sleep(600)
        if adresse_publique["url"]:
            publier(adresse_publique["url"])

# ---------------------------------------------------------------- mises à jour automatiques
def version_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)

def verifier_maj(srv=None):
    """Regarde sur GitHub s'il y a une nouvelle version ; si oui, la télécharge et redémarre."""
    if not CFG.get("mises_a_jour", True):
        return
    depot = CFG["depot"]
    try:
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{depot}/main/web/version.json?t={int(time.time())}", timeout=15) as r:
            distante = json.loads(r.read())
    except Exception:
        return
    if version_tuple(distante.get("pc", "0")) <= version_tuple(VERSION):
        return
    log(f"⬇ Mise à jour de Flixora {VERSION} → {distante.get('pc')}…")
    try:
        with urllib.request.urlopen(f"https://codeload.github.com/{depot}/zip/refs/heads/main", timeout=120) as r:
            archive = zipfile.ZipFile(io.BytesIO(r.read()))
        for info in archive.infolist():
            morceaux = info.filename.split("/", 1)
            if len(morceaux) < 2 or info.is_dir():
                continue
            rel = morceaux[1]
            if rel.startswith("web/"):
                cible = os.path.join(WEB, rel[4:])
            elif rel in ("pc/serveur.py", "pc/LANCER-FLIXORA.bat"):
                cible = os.path.join(ICI, rel[3:])
            else:
                continue
            cible = os.path.normpath(cible)
            if not cible.startswith(os.path.normpath(os.path.join(ICI, ".."))):
                continue
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            with open(cible + ".maj", "wb") as f:
                f.write(archive.read(info))
            os.replace(cible + ".maj", cible)
    except Exception as e:
        log("⚠ Mise à jour ratée, on garde l'ancienne version :", e)
        return
    log("✔ Mise à jour installée, redémarrage…")
    redemarrer()

def redemarrer():
    p = processus_tunnel["p"]
    if p and p.poll() is None:
        p.terminate()
    os._exit(42)   # LANCER-FLIXORA.bat relance tout seul le programme

def boucle_maj():
    while True:
        verifier_maj()
        time.sleep(3600)

def ip_locale():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]; s.close(); return ip
    except Exception:
        return "127.0.0.1"

# ---------------------------------------------------------------- démarrage
def main():
    port = int(CFG["port"])
    verifier_maj()
    with open(os.path.join(ICI, "CLE-POUR-VERCEL.txt"), "w", encoding="utf-8") as f:
        f.write("Dans Vercel > ton projet > Settings > Environment Variables :\n\n"
                f"Nom   : FLIXORA_CLE\nValeur: {CFG['cle']}\n")
    srv = Serveur(("0.0.0.0", port), Flixora)
    print()
    print("  ███████ ██      ██ ██   ██  ██████  ██████   █████ ")
    print("  ██      ██      ██  ██ ██  ██    ██ ██   ██ ██   ██")
    print("  █████   ██      ██   ███   ██    ██ ██████  ███████")
    print("  ██      ██      ██  ██ ██  ██    ██ ██   ██ ██   ██")
    print("  ██      ███████ ██ ██   ██  ██████  ██   ██ ██   ██   v" + VERSION + " — fait par math_0235")
    print()
    log("Dossier des vidéos :", DOSSIER)
    nb = len(catalogue()["elements"])
    log(f"{nb} film(s)/série(s) trouvé(s).")
    if not FFMPEG:
        log("(Astuce : installe ffmpeg pour avoir les images des vidéos automatiquement)")
    log(f"À la maison : http://localhost:{port}  ou  http://{ip_locale()}:{port}")
    if CFG.get("tunnel", True):
        threading.Thread(target=tunnel, args=(port,), daemon=True).start()
        threading.Thread(target=republier, daemon=True).start()
    threading.Thread(target=boucle_maj, daemon=True).start()
    log("Laisse cette fenêtre ouverte. Ferme-la pour éteindre Flixora.")
    if "--sans-navigateur" not in sys.argv:
        threading.Timer(1.5, lambda: webbrowser.open(f"http://localhost:{port}")).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        p = processus_tunnel["p"]
        if p and p.poll() is None:
            p.terminate()

if __name__ == "__main__":
    main()
