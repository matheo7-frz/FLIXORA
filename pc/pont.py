# -*- coding: utf-8 -*-
"""
FLIXORA — fin du pont web.
On revient à l'ancien FLIXORA (APK + FLIXORA PC, privé) : ce programme se retire tout seul
et rouvre FLIXORA PC normalement, avec sa fenêtre.
"""
import os, subprocess, sys, time

ICI = os.path.dirname(os.path.abspath(__file__))

print("\n   F L I X O R A\n")
print("   Le site FLIXORA est fermé : retour à ton FLIXORA d'avant (privé).\n")

# 1) ne plus démarrer avec Windows
try:
    raccourci = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu", "Programs", "Startup", "FLIXORA serveur.lnk")
    if os.path.isfile(raccourci):
        os.remove(raccourci)
        print("   ✔ Démarrage automatique du site retiré.")
except Exception:
    pass

# 2) rouvrir FLIXORA PC normalement (avec sa fenêtre)
fx = os.path.join(ICI, "FLIXORA_PC.pyw")
if os.path.isfile(fx):
    py = sys.executable
    if os.name == "nt" and py.lower().endswith("python.exe") and os.path.isfile(py[:-10] + "pythonw.exe"):
        py = py[:-10] + "pythonw.exe"
    time.sleep(3)   # le temps que l'ancien serveur caché se ferme
    subprocess.Popen([py, fx], cwd=ICI, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    print("   ✔ FLIXORA PC s'ouvre normalement.")

print("\n   Tu peux fermer cette fenêtre. Ce dossier n'est plus nécessaire.\n")
sys.exit(0)
