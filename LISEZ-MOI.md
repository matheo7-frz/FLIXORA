# FLIXORA — version web

La même appli que FLIXORA, mais dans le navigateur (Chrome, Opera…), ouverte à tout le monde.
L'ancien FLIXORA (APK + FLIXORA PC) n'est pas modifié.

## Sur le PC
1. Ouvre **FLIXORA PC** comme d'habitude (c'est lui qui a tes films et séries).
2. Double-clic sur `pc/DEMARRER-FLIXORA.bat` : il ouvre FLIXORA PC et le « pont ». Laisse la fenêtre ouverte.
   Le pont ouvre FLIXORA PC au site **en lecture seule** : personne ne peut rien changer sur ton PC,
   et le code de FLIXORA PC reste sur ton PC.

## Vercel (une seule fois)
- Settings → Environments → Production → Branch Tracking : `site-web` → Save.
- Storage → Upstash for Redis → Connect au projet.
- Settings → Environment Variables : `FLIXORA_CLE` = la clé de `pc/CLE-POUR-VERCEL.txt` (créé par le pont).
- Deployments → ⋯ → Redeploy.

## Mises à jour
Change `"pont"` dans `web/version.json` : le pont du PC se met à jour tout seul.
Le site se met à jour sur Vercel à chaque envoi sur la branche `site-web`.
