"""Lance vraiment FLIXORA Server (serveur + fenêtre) avant chaque publication.
S'il plante, la mise à jour n'est pas envoyée aux PC."""
import importlib.util, json, os, shutil, sys, tempfile, threading, time, urllib.request

src = os.path.abspath(sys.argv[1])
work = tempfile.mkdtemp()
lib = os.path.join(work, "films", "Films")
os.makedirs(lib)
open(os.path.join(lib, "Essai (2020).mp4"), "wb").write(b"\0" * 2048)
shutil.copy(src, os.path.join(work, "fx.py"))
with open(os.path.join(work, "flixora_config.json"), "w") as f:
    json.dump({"folder": os.path.join(work, "films"), "code": "4321",
               "dav": [{"url": "http://127.0.0.1:9/dav", "user": "a", "pwd": "b", "name": "Koofr", "preset": "koofr"}],
               "peers": [{"url": "http://127.0.0.1:9", "key": "x", "name": "Autre"}],
               "extra_folders": [os.path.join(work, "absent")]}, f)
os.chdir(work)
spec = importlib.util.spec_from_file_location("fx", os.path.join(work, "fx.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
m.funnel_start = lambda *a, **k: None
m.check_update = lambda *a, **k: None
m.make_desktop_shortcut = lambda *a, **k: None

import tkinter as tk
errors = []
tk.Tk.report_callback_exception = lambda self, *exc: errors.append("".join(__import__("traceback").format_exception(*exc)))
real_mainloop = tk.Tk.mainloop
result = {}


def checks(root):
    try:
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/api/ping" % m.PORT, headers={"X-Code": "4321"}), timeout=10)
        result["ping"] = json.loads(r.read().decode()).get("ok")
        t0 = time.time()
        r = urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d/api/catalog" % m.PORT, headers={"X-Code": "4321"}), timeout=30)
        result["titres"] = len(json.loads(r.read().decode()).get("items", []))
        result["catalogue_s"] = round(time.time() - t0, 1)
        if result["catalogue_s"] > 8:
            errors.append("la liste des films met %.1f s : les téléphones afficheraient « hors ligne »" % result["catalogue_s"])
    except Exception as e:
        errors.append("le serveur ne répond pas : %r" % e)


def mainloop(self, *a):
    self.after(4000, lambda: threading.Thread(target=checks, args=(self,), daemon=True).start())
    self.after(20000, self.destroy)
    real_mainloop(self, *a)


tk.Tk.mainloop = mainloop
m.run_gui()
time.sleep(1)
print("serveur :", result)
if errors or not result.get("ping"):
    print("\n".join(errors) or "pas de réponse du serveur")
    sys.exit(1)
print("FLIXORA Server démarre correctement ✓")
