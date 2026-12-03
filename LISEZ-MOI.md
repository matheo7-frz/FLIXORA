# FLIXORA — fait par math_0235

Le Netflix de math_0235 : un **site** (Vercel), une **appli Android** (APK) et un **programme sur le PC**
qui envoie les vidéos. Tout le monde peut regarder, même de loin, tant que le PC est allumé.
On peut aussi **télécharger** un film ou un épisode pour le regarder **sans internet**.

> L'ancienne version de FLIXORA est gardée dans la branche `ancienne-version`.

```
web/      → le site (Vercel) — l'appli Android affiche ce site
api/      → garde l'adresse du PC pour le site
pc/       → le programme du PC : double-clic sur LANCER-FLIXORA.bat
assets/   → logo de l'appli
.github/  → fabrique FLIXORA.apk tout seul (onglet Releases)
```

## Mise en route (une seule fois)
1. **Vercel** : Add New → Project → importe `FLIXORA`. Dans « Project Name », écris **flixora-math0235**, puis Deploy.
   Ensuite onglet **Storage** → crée **Upstash for Redis** (gratuit) → connecte-le au projet.
2. **PC** : télécharge ce dépôt (Code → Download ZIP), décompresse, double-clic sur `pc/LANCER-FLIXORA.bat`.
   Il crée `pc/CLE-POUR-VERCEL.txt` : mets cette clé dans Vercel → Settings → Environment Variables
   (nom `FLIXORA_CLE`), puis Deployments → ⋯ → **Redeploy**. Relance `LANCER-FLIXORA.bat`.
3. **Téléphone** : Releases → **FLIXORA.apk**. Elle s'installe par-dessus l'ancienne.

Si Vercel donne une autre adresse que `flixora-math0235.vercel.app` : mets-la dans `pc/config.json` (`"site"`)
et dans GitHub → Settings → Secrets and variables → Actions → **Variables** → `SITE_URL`.

## Ranger les vidéos
Dans `pc/Mettez vos vidéos/` :
- une vidéo seule = un **film** (`Mon film.mp4`, + `Mon film.jpg` pour l'affiche, `Mon film.txt` pour le résumé)
- un dossier = une **série** (`Stalk/Épisode 1.mp4`, `Stalk/affiche.jpg`, `Stalk/description.txt`)
- des saisons : `Stalk/Saison 1/…`, `Stalk/Saison 2/…`

Format conseillé : **.mp4**. Sans affiche, une image est prise dans la vidéo toute seule.
Pour utiliser un autre dossier, change `"dossier"` dans `pc/config.json`.

## Les mises à jour
Change les numéros dans `web/version.json` :
- `"site"` → le site et l'appli proposent « Mettre à jour » (Vercel republie tout seul)
- `"pc"` → le programme du PC se met à jour et redémarre tout seul (il vérifie toutes les heures)
- `"apk"` → GitHub fabrique une nouvelle FLIXORA.apk et l'appli propose de la télécharger

## Les comptes (Discord, Gmail, Hotmail, e-mail)
1. Sur **supabase.com** : New project → nom `flixora` → région Paris.
2. **SQL Editor** → colle le contenu de `supabase/flixora.sql` → Run.
3. **Project Settings → API Keys** : copie l'URL du projet et la clé **publishable** dans `web/config.js` (sur GitHub, bouton ✏️).
4. **Authentication → URL Configuration** : Site URL = `https://flixora-math0235.vercel.app`, et ajoute la même adresse dans Redirect URLs.
5. **Authentication → Sign In / Providers** :
   - E-mail : déjà activé.
   - **Discord** : crée une appli sur discord.com/developers → OAuth2 → Redirect = l'adresse « Callback URL » montrée par Supabase. Colle Client ID + Secret dans Supabase.
   - **Google (Gmail)** : console.cloud.google.com → Identifiants → ID client OAuth (Application Web) → même Callback URL. Colle ID + secret.
   - **Azure (Hotmail/Outlook)** : portal.azure.com → Inscriptions d'applications → « Comptes Microsoft personnels » → même Callback URL. Colle ID + secret.
Tant que `web/config.js` est vide, le site marche sans connexion.
