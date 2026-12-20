#!/usr/bin/env bash
# FLIXORA Server en ligne — installation sur un serveur Linux (Oracle Cloud gratuit, Ubuntu).
# Lance : curl -fsSL https://raw.githubusercontent.com/matheo7-frz/FLIXORA/main/serveur-en-ligne/installer.sh | bash
set -euo pipefail

DIR="$HOME/flixora"
FILMS="$HOME/Mettez vos films et séries"
RAW="https://raw.githubusercontent.com/matheo7-frz/FLIXORA/pc-update"

echo "== FLIXORA : installation des outils (2 à 5 minutes)…"
sudo apt-get update -qq
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3 python3-pip ffmpeg curl >/dev/null
python3 -m pip install -q --user --break-system-packages discord.py 2>/dev/null \
  || python3 -m pip install -q --user discord.py

echo "== FLIXORA : téléchargement du programme…"
mkdir -p "$DIR" "$FILMS"
curl -fsSL "$RAW/FLIXORA_PC.pyw" -o "$DIR/FLIXORA_PC.pyw"

# Réparation du dossier des films : la config copiée depuis Windows contient « C:\… »
cat > "$DIR/reparer_dossier.py" <<'PY'
import json, os
cfg_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "flixora_config.json")
films = os.path.join(os.path.expanduser("~"), "Mettez vos films et séries")
try:
    cfg = json.load(open(cfg_path, encoding="utf-8"))
except Exception:
    raise SystemExit(0)
if not str(cfg.get("folder", "")).startswith("/"):
    cfg["folder"] = films
    cfg["extra_folders"] = [f for f in cfg.get("extra_folders", []) if str(f).startswith("/")]
    json.dump(cfg, open(cfg_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("Dossier des films réglé sur", films)
PY

echo "== FLIXORA : démarrage automatique 24 h/24…"
sudo tee /etc/systemd/system/flixora.service >/dev/null <<UNIT
[Unit]
Description=FLIXORA Server
After=network-online.target
Wants=network-online.target

[Service]
User=$USER
WorkingDirectory=$DIR
ExecStartPre=/usr/bin/python3 $DIR/reparer_dossier.py
ExecStart=/usr/bin/python3 $DIR/FLIXORA_PC.pyw --sans-fenetre
Restart=always
RestartSec=10
Environment=PYTHONUNBUFFERED=1

[Install]
WantedBy=multi-user.target
UNIT
sudo systemctl daemon-reload
sudo systemctl enable --now flixora >/dev/null

echo
echo "✓ FLIXORA Server tourne. Il redémarre tout seul et se met à jour tout seul."
echo "  Films : $FILMS"
echo "  Voir ce qu'il fait : journalctl -u flixora -f"
