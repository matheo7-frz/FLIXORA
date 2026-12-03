# -*- coding: utf-8 -*-
"""
FLIXORA web — le « pont » du PC.

Il ouvre ton FLIXORA PC (l'ancien programme, qu'on ne touche pas) au site web,
pour que tout le monde puisse regarder tes films et séries :
- seulement en lecture (catalogue, affiches, vidéos) : personne ne peut rien modifier sur ton PC ;
- le code secret de FLIXORA PC reste sur ton PC, il n'est jamais envoyé au site ;
- tunnel Cloudflare gratuit + adresse envoyée automatiquement au site Vercel ;
- se met à jour tout seul.
"""
import http.client, io, json, os, re, secrets, shutil, socket, subprocess, sys, threading, time, zipfile
import urllib.error, urllib.request, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qsl, urlencode

ICI = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(ICI, "pont_config.json")
VERSION = "1.0.0"
PORT_FLIXORA = 8787   # port de FLIXORA PC
AUTORISE = ("/api/catalog", "/api/probe/", "/api/ping", "/media/", "/img/", "/live/")


def log(*a):
    print(time.strftime("[%H:%M:%S]"), *a, flush=True)


def charger_config():
    cfg = {"site": "https://flixora-sigma.vercel.app", "depot": "matheo7-frz/FLIXORA", "branche": "site-web",
           "cle": secrets.token_urlsafe(24), "port": 8790, "flixora_pc": "", "mises_a_jour": True, "tunnel": True,
           # vitesse max envoyée par ton PC (en mégabits/s), pour ne pas faire laguer ton réseau
           "debit_max_mbits": 15, "debit_telechargement_mbits": 10, "debit_jeu_mbits": 5, "reglages_v": 3,
           "jeux": ["FortniteClient-Win64-Shipping.exe", "FortniteLauncher.exe", "VALORANT-Win64-Shipping.exe", "cs2.exe",
                    "RocketLeague.exe", "GTA5.exe", "GTA5_Enhanced.exe", "r5apex.exe", "cod.exe", "ModernWarfare.exe",
                    "javaw.exe", "Minecraft.Windows.exe", "RobloxPlayerBeta.exe", "League of Legends.exe", "EscapeFromTarkov.exe"]}
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding="utf-8") as f:
            cfg.update(json.load(f))
    if cfg.get("reglages_v", 1) < 3:          # réglé sur l'envoi de la connexion (≈ 23 Mb/s)
        cfg.update({"debit_max_mbits": 15, "debit_telechargement_mbits": 10, "debit_jeu_mbits": 5, "reglages_v": 3})
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    return cfg


CFG = charger_config()
try:
    with open(os.path.join(ICI, "version.json"), encoding="utf-8") as _f:
        VERSION = json.load(_f).get("pont", VERSION)
except Exception:
    pass


# ---------------------------------------------------------------- trouver FLIXORA PC
def chercher_config_flixora():
    """Cherche flixora_config.json (le fichier de FLIXORA PC) sur le PC."""
    if CFG.get("flixora_pc") and os.path.isfile(CFG["flixora_pc"]):
        return CFG["flixora_pc"]
    maison = os.path.expanduser("~")
    la = os.environ.get("LOCALAPPDATA", ""); ad = os.environ.get("APPDATA", "")
    departs = [ICI, os.path.dirname(ICI), os.path.join(la, "FLIXORA"), os.path.join(ad, "FLIXORA"), os.path.join(la, "Programs"), os.path.join(maison, "OneDrive", "Bureau"), os.path.join(maison, "OneDrive", "Desktop"),
               os.path.join(maison, "Desktop"), os.path.join(maison, "Bureau"), os.path.join(maison, "Downloads"),
               os.path.join(maison, "Téléchargements"), os.path.join(maison, "Documents"), maison]
    vus = set()
    for d in departs:
        if not os.path.isdir(d) or d in vus:
            continue
        vus.add(d)
        base = d.count(os.sep)
        for racine, dossiers, fichiers in os.walk(d):
            if racine.count(os.sep) - base >= 4:
                dossiers[:] = []
            dossiers[:] = [x for x in dossiers if not x.startswith(".") and x not in ("AppData", "node_modules", "$Recycle.Bin")]
            if "flixora_config.json" in fichiers:
                p = os.path.join(racine, "flixora_config.json")
                CFG["flixora_pc"] = p
                with open(CONFIG, "w", encoding="utf-8") as f:
                    json.dump(CFG, f, indent=2, ensure_ascii=False)
                return p
    return None


cache_code = {"t": 0, "code": ""}
def code_flixora():
    if time.time() - cache_code["t"] > 10:
        p = chercher_config_flixora()
        try:
            with open(p, encoding="utf-8") as f:
                cache_code["code"] = str(json.load(f).get("code", ""))
        except Exception:
            cache_code["code"] = str(CFG.get("code_flixora", ""))
        cache_code["t"] = time.time()
    return cache_code["code"]


# ---------------------------------------------------------------- limite de vitesse (anti-lag)
class Limiteur:
    """Ne laisse pas sortir plus de X octets par seconde (partagé entre tous les spectateurs)."""
    def __init__(self, mbits):
        self.verrou = threading.Lock()
        self.regler(mbits)
        self.dispo = 0
        self.t = time.monotonic()

    def regler(self, mbits):
        self.debit = max(0.25, float(mbits)) * 1_000_000 / 8

    def attendre(self, n):
        while True:
            with self.verrou:
                maint = time.monotonic()
                # réserve de 0,1 s seulement : pas de grosse rafale qui ferait monter ton ping
                self.dispo = min(self.debit * 0.1, self.dispo + (maint - self.t) * self.debit)
                self.t = maint
                if self.dispo >= n or (n > self.debit * 0.1 and self.dispo >= self.debit * 0.1):
                    self.dispo -= n
                    return
                manque = (n - self.dispo) / self.debit
            time.sleep(min(manque, 0.25))


LIMITE_TOTALE = Limiteur(CFG.get("debit_max_mbits", 15))
LIMITE_DL = Limiteur(CFG.get("debit_telechargement_mbits", 10))
etat_jeu = {"actif": False}
verrou_dl = threading.Semaphore(1)     # un seul téléchargement à la fois pour tout le monde


def surveiller_jeux():
    """Mode jeu : si un jeu est ouvert sur le PC, FLIXORA ralentit pour ne pas te faire laguer."""
    jeux = {j.lower() for j in CFG.get("jeux", [])}
    while True:
        actif = False
        if os.name == "nt" and jeux:
            try:
                sortie = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, timeout=15,
                                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.lower()
                actif = any('"' + j + '"' in sortie for j in jeux)
            except Exception:
                pass
        if actif != etat_jeu["actif"]:
            etat_jeu["actif"] = actif
            if actif:
                LIMITE_TOTALE.regler(CFG.get("debit_jeu_mbits", 5))
                LIMITE_DL.regler(min(2, CFG.get("debit_jeu_mbits", 5)))
                log("🎮 Jeu détecté : FLIXORA ralentit pour que tu ne lagues pas.")
            else:
                LIMITE_TOTALE.regler(CFG.get("debit_max_mbits", 15))
                LIMITE_DL.regler(CFG.get("debit_telechargement_mbits", 10))
                log("🎮 Jeu fermé : FLIXORA reprend sa vitesse normale.")
        time.sleep(15)


# ---------------------------------------------------------------- pont (lecture seule)
class Pont(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Range, Content-Type")
        self.send_header("Access-Control-Expose-Headers", "Content-Range, Content-Length, Accept-Ranges")

    def repondre(self, code, obj):
        corps = json.dumps(obj).encode()
        self.send_response(code); self.cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(corps))); self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corps)

    def do_OPTIONS(self):
        self.send_response(204); self.cors()
        self.send_header("Content-Length", "0"); self.end_headers()

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        u = urlparse(self.path)
        chemin = u.path
        if not chemin.startswith(AUTORISE) or ".." in chemin:
            return self.repondre(403, {"error": "interdit"})
        tout = dict(parse_qsl(u.query))
        telecharger = chemin.startswith("/media/") and tout.get("dl") == "1"
        hors_ligne = chemin.startswith("/media/") and tout.get("fxdl") == "1"   # téléchargement pour regarder sans réseau
        nom = re.sub(r'[\\/:*?"<>|\r\n]', " ", tout.get("nom", "video.mp4"))[:150]
        q = [(k, v) for k, v in parse_qsl(u.query) if k not in ("c", "dl", "nom", "fxdl")]
        if chemin == "/api/catalog":
            q = [(k, v) for k, v in q if k != "fast"] + [("fast", "1")]
        code = code_flixora()
        q.append(("c", code))
        entetes = {"X-Code": code}
        if self.headers.get("Range"):
            entetes["Range"] = self.headers["Range"]
        try:
            c = http.client.HTTPConnection("127.0.0.1", PORT_FLIXORA, timeout=60)
            c.request(self.command, chemin + "?" + urlencode(q), headers=entetes)
            r = c.getresponse()
        except Exception:
            return self.repondre(502, {"error": "FLIXORA PC n'est pas ouvert"})
        if chemin == "/api/catalog":
            # on enlève les infos privées du PC (adresses, réveil à distance…)
            try:
                data = json.loads(r.read() or b"{}")
                for k in ("hosts", "wake", "relay", "tickets", "owner"):
                    data.pop(k, None)
                return self.repondre(r.status, data)
            finally:
                c.close()
        try:
            self.send_response(r.status); self.cors()
            longueur = None
            for k, v in r.getheaders():
                kl = k.lower()
                if kl in ("content-type", "content-length", "content-range", "accept-ranges", "cache-control", "last-modified"):
                    self.send_header(k, v)
                    if kl == "content-length":
                        longueur = v
            if telecharger:
                from urllib.parse import quote
                self.send_header("Content-Disposition", "attachment; filename*=UTF-8''" + quote(nom))
            if longueur is None:
                self.send_header("Connection", "close")
                self.close_connection = True
            self.end_headers()
            if self.command == "HEAD":
                return
            if hors_ligne and not verrou_dl.acquire(timeout=1):
                pass   # un autre téléchargement est en cours : on avance quand même, mais tout doucement
            else:
                hors_ligne = hors_ligne and "pris"
            try:
                while True:
                    bloc = r.read(16 * 1024)
                    if not bloc:
                        break
                    if hors_ligne:
                        LIMITE_DL.attendre(len(bloc))
                    LIMITE_TOTALE.attendre(len(bloc))
                    self.wfile.write(bloc)
            finally:
                if hors_ligne == "pris":
                    verrou_dl.release()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, socket.timeout):
            pass
        finally:
            c.close()


class Serveur(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        # un navigateur qui ferme sa connexion (changement de page, de vidéo…) : normal, on n'affiche rien
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionError, socket.timeout, TimeoutError, OSError)):
            return
        super().handle_error(request, client_address)


# ---------------------------------------------------------------- tunnel public
CLOUDFLARED = os.path.join(ICI, "cloudflared.exe" if os.name == "nt" else "cloudflared")
URL_CLOUDFLARED = ("https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe"
                   if os.name == "nt" else
                   "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64")
etat = {"url": None, "proc": None}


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
    try:
        corps = json.dumps({"url": url, "cle": CFG["cle"]}).encode()
        req = urllib.request.Request(CFG["site"].rstrip("/") + "/api/serveur", data=corps,
                                     headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(req, timeout=15) as r:
            return bool(json.loads(r.read() or b"{}").get("ok"))
    except urllib.error.HTTPError as e:
        if e.code == 401:
            log("⚠ Vercel refuse : mets la clé de CLE-POUR-VERCEL.txt dans Vercel (FLIXORA_CLE), puis Redeploy.")
        else:
            log("⚠ Le site Vercel ne répond pas :", e)
    except Exception as e:
        log("⚠ Le site Vercel ne répond pas :", e)
    return False


def tunnel(port):
    while True:
        try:
            p = subprocess.Popen([installer_cloudflared(), "tunnel", "--no-autoupdate", "--url", f"http://localhost:{port}"],
                                 stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            etat["proc"] = p
            for ligne in p.stdout:
                m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", ligne)
                if m and m.group(0) != etat["url"]:
                    etat["url"] = m.group(0)
                    time.sleep(4)
                    if publier(m.group(0)):
                        log("🌍 FLIXORA est en ligne pour tout le monde :", CFG["site"])
                    else:
                        log("   Lien direct en attendant :", CFG["site"].rstrip("/") + "/?serveur=" + m.group(0))
            p.wait()
        except Exception as e:
            log("Tunnel coupé :", e)
        etat["url"] = None
        log("Nouvel essai du tunnel dans 10 secondes…")
        time.sleep(10)


def republier():
    while True:
        time.sleep(600)
        if etat["url"]:
            publier(etat["url"])


# ---------------------------------------------------------------- serveur FLIXORA PC (caché)
FICHIER_FX = os.path.join(ICI, "FLIXORA_PC.pyw")
serveur_fx = {"p": None}


def flixora_repond():
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT_FLIXORA}/api/ping", timeout=2):
            return True
    except Exception:
        return False


def lancer_flixora_pc():
    if flixora_repond() or not os.path.isfile(FICHIER_FX):
        return
    py = sys.executable
    if os.name == "nt" and py.lower().endswith("python.exe") and os.path.isfile(py[:-10] + "pythonw.exe"):
        py = py[:-10] + "pythonw.exe"
    serveur_fx["p"] = subprocess.Popen([py, FICHIER_FX, "--sans-fenetre"], cwd=ICI,
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    for _ in range(20):
        if flixora_repond():
            return
        time.sleep(1)


def arreter_flixora_pc():
    p = serveur_fx["p"]
    if p and p.poll() is None:
        p.terminate()
        try:
            p.wait(10)
        except Exception:
            p.kill()
    serveur_fx["p"] = None


def surveiller_flixora_pc():
    # s'il plante, on le relance tout seul
    while True:
        time.sleep(30)
        p = serveur_fx["p"]
        if p is not None and p.poll() is not None and not flixora_repond():
            log("Le serveur FLIXORA s'est arrêté, je le relance…")
            serveur_fx["p"] = None
            lancer_flixora_pc()


def maj_flixora_pc():
    """Nouvelle version de FLIXORA PC dans les Releases GitHub ? On la prend et on relance le serveur."""
    if not CFG.get("mises_a_jour", True) or not os.path.isfile(FICHIER_FX):
        return
    fichier_v = os.path.join(ICI, "flixora_pc_version.txt")
    try:
        req = urllib.request.Request(f"https://api.github.com/repos/{CFG['depot']}/releases/latest",
                                     headers={"Accept": "application/vnd.github+json", "User-Agent": "FLIXORA"})
        with urllib.request.urlopen(req, timeout=20) as r:
            rel = json.loads(r.read())
    except Exception:
        return
    tag = rel.get("tag_name", "")
    actuel = open(fichier_v, encoding="utf-8").read().strip() if os.path.isfile(fichier_v) else ""
    if not actuel:
        open(fichier_v, "w", encoding="utf-8").write(tag)
        return
    if not tag or tag == actuel:
        return
    lien = next((a["browser_download_url"] for a in rel.get("assets", []) if a.get("name") == "FLIXORA_PC.pyw"), None)
    if not lien:
        return
    log(f"⬇ Mise à jour du serveur FLIXORA {actuel} → {tag}…")
    try:
        with urllib.request.urlopen(lien, timeout=120) as r:
            donnees = r.read()
        if len(donnees) < 50000 or b"FLIXORA" not in donnees[:2000]:
            raise ValueError("fichier incomplet")
        with open(FICHIER_FX + ".maj", "wb") as f:
            f.write(donnees)
        gere = serveur_fx["p"] is not None
        if gere:
            arreter_flixora_pc()
        os.replace(FICHIER_FX + ".maj", FICHIER_FX)
        open(fichier_v, "w", encoding="utf-8").write(tag)
        if gere:
            lancer_flixora_pc()
        log("✔ Serveur FLIXORA à jour.")
    except Exception as e:
        log("⚠ Mise à jour du serveur ratée :", e)


# ---------------------------------------------------------------- mises à jour
def vtuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v))[:3]) or (0,)


def verifier_maj():
    if not CFG.get("mises_a_jour", True):
        return
    depot, br = CFG["depot"], CFG["branche"]
    try:
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{depot}/{br}/web/version.json?t={int(time.time())}", timeout=15) as r:
            distante = json.loads(r.read())
    except Exception:
        return
    if vtuple(distante.get("pont", "0")) <= vtuple(VERSION):
        return
    log(f"⬇ Mise à jour du pont {VERSION} → {distante.get('pont')}…")
    try:
        with urllib.request.urlopen(f"https://codeload.github.com/{depot}/zip/refs/heads/{br}", timeout=120) as r:
            archive = zipfile.ZipFile(io.BytesIO(r.read()))
        cibles = {"pc/pont.py": "pont.py", "web/version.json": "version.json"}
        for info in archive.infolist():
            parts = info.filename.split("/", 1)
            if len(parts) < 2 or info.is_dir() or parts[1] not in cibles:
                continue
            cible = os.path.join(ICI, cibles[parts[1]])
            with open(cible + ".maj", "wb") as f:
                f.write(archive.read(info))
            os.replace(cible + ".maj", cible)
    except Exception as e:
        log("⚠ Mise à jour ratée :", e)
        return
    log("✔ Mise à jour installée, redémarrage…")
    arreter_flixora_pc()
    p = etat["proc"]
    if p and p.poll() is None:
        p.terminate()
    os._exit(42)


def boucle_maj():
    # comme l'appli : on regarde toutes les 5 minutes s'il y a une mise à jour
    while True:
        time.sleep(300)
        maj_flixora_pc()
        verifier_maj()


# ---------------------------------------------------------------- démarrage
def main():
    verifier_maj()
    maj_flixora_pc()
    log("Démarrage du serveur FLIXORA…")
    lancer_flixora_pc()
    threading.Thread(target=surveiller_flixora_pc, daemon=True).start()
    with open(os.path.join(ICI, "CLE-POUR-VERCEL.txt"), "w", encoding="utf-8") as f:
        f.write("Dans Vercel > ton projet > Settings > Environment Variables :\n\n"
                f"Nom   : FLIXORA_CLE\nValeur: {CFG['cle']}\n")
    print("\n   F L I X O R A   —   web   (v" + VERSION + ")\n")
    cfg_fx = chercher_config_flixora()
    if cfg_fx:
        log("FLIXORA PC trouvé :", os.path.dirname(cfg_fx))
    elif not CFG.get("code_flixora"):
        print()
        code = input("  Tape le CODE affiché dans la fenêtre FLIXORA PC (en rouge, ex : 6739) puis Entrée : ").strip()
        CFG["code_flixora"] = re.sub(r"\D", "", code)
        with open(CONFIG, "w", encoding="utf-8") as f:
            json.dump(CFG, f, indent=2, ensure_ascii=False)
    # vérifier que le code marche
    try:
        req = urllib.request.Request(f"http://127.0.0.1:{PORT_FLIXORA}/api/ping?c={code_flixora()}")
        with urllib.request.urlopen(req, timeout=3) as r:
            if json.loads(r.read()).get("ok"):
                log("Code FLIXORA PC correct ✔")
            else:
                log("⚠ Code FLIXORA PC faux : supprime pont_config.json et relance pour le retaper.")
    except Exception:
        pass
    ok = False
    for _ in range(15):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT_FLIXORA}/api/ping", timeout=2):
                ok = True
                break
        except Exception:
            time.sleep(1)
    if ok:
        log("Serveur FLIXORA ouvert ✔")
        try:
            with open(chercher_config_flixora() or "", encoding="utf-8") as f:
                log("Dossier des vidéos :", json.load(f).get("folder", "?"))
            ips = []
            try:
                so = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); so.connect(("8.8.8.8", 80)); ips.append(so.getsockname()[0]); so.close()
            except Exception:
                pass
            log(f"Appli FLIXORA (relier à la main) : adresse {ips[0] if ips else '?'}  ·  code {code_flixora()}")
            req = urllib.request.Request(f"http://127.0.0.1:{PORT_FLIXORA}/api/catalog?fast=1&c={code_flixora()}",
                                         headers={"X-Code": code_flixora()})
            with urllib.request.urlopen(req, timeout=30) as r:
                items = json.loads(r.read()).get("items", [])
            films = sum(1 for i in items if i.get("type") != "serie")
            series = [i for i in items if i.get("type") == "serie"]
            eps = sum(len(s_.get("episodes", [])) for i in series for s_ in i.get("seasons", []))
            log(f"{films} films · {len(series)} séries · {eps} épisodes")
        except Exception:
            pass
    else:
        log("⚠ Le serveur FLIXORA ne répond pas : relance DEMARRER-FLIXORA.bat.")
    port = int(CFG["port"])
    srv = Serveur(("127.0.0.1", port), Pont)
    if CFG.get("tunnel", True):
        threading.Thread(target=tunnel, args=(port,), daemon=True).start()
        threading.Thread(target=republier, daemon=True).start()
    threading.Thread(target=boucle_maj, daemon=True).start()
    threading.Thread(target=surveiller_jeux, daemon=True).start()
    log(f"Vitesse max : {CFG.get('debit_max_mbits', 15)} Mb/s (téléchargements {CFG.get('debit_telechargement_mbits', 10)} Mb/s, "
        f"en jeu {CFG.get('debit_jeu_mbits', 5)} Mb/s) — à changer dans pont_config.json")
    log("Laisse cette fenêtre ouverte : c'est ton serveur. Ferme-la pour couper FLIXORA.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        p = etat["proc"]
        if p and p.poll() is None:
            p.terminate()
        arreter_flixora_pc()


if __name__ == "__main__":
    main()
