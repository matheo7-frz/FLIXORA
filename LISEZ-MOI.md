# FLIXORA

Ton Netflix à toi : tes films et séries sur ton téléphone, même sans réseau et PC éteint.
fait par math_0235

## Ce qu'il y a dedans

- `android/` : l'appli du téléphone (APK)
- `pc/` : le programme du PC qui envoie tes films au téléphone
- `.github/workflows/` : fabrique l'APK tout seul sur GitHub

## 1. Fabriquer l'APK (une seule fois, avec GitHub)

1. Sur github.com, crée un nouveau dépôt (par exemple `flixora`).
2. Clique sur **uploading an existing file** et glisse **tout le contenu** de ce dossier
   (les dossiers `android`, `pc`, `.github` et ce fichier). Clique sur **Commit changes**.
   Le dossier `.github` est caché sous Windows : active « Éléments masqués » dans l'Explorateur.
3. Va dans l'onglet **Actions** : « Construire l'APK FLIXORA » tourne (environ 3 à 5 minutes).
4. Quand c'est vert, va dans **Releases** (à droite sur la page du dépôt) et télécharge
   **FLIXORA.apk** depuis ton téléphone. Installe-le (autorise « sources inconnues » si on te le demande).

À chaque fois que tu changes quelque chose et que tu le renvoies sur GitHub, un nouvel APK est fabriqué.
Il s'installe par-dessus l'ancien sans perdre tes films ni où tu t'es arrêté.

## 2. Le programme PC

1. Installe Python (python.org) si tu ne l'as pas, en cochant **Add Python to PATH**.
2. Double-clique sur `pc/LANCER_FLIXORA_PC.bat`.
3. Un dossier **« Mettez vos films et séries »** est créé sur ton PC (hors de OneDrive), avec un raccourci sur ton Bureau.
4. Si Windows demande d'autoriser Python sur le réseau, coche **réseau privé** et accepte.
5. Coche « Lancer FLIXORA PC au démarrage de Windows » si tu veux qu'il tourne tout le temps.

(Ça fonctionne avec le Contrôle intelligent des applications parce que ce n'est pas un .exe.)

## 3. Mettre tes films et séries

Tout va dans **un seul dossier** : « Mettez vos films et séries ».

```
Mettez vos films et séries/
  Interstellar.mp4              <- une vidéo seule = un film
  Inception (2010)/             <- un dossier avec une vidéo = un film
    film.mkv
    affiche.jpg                 <- affiche (facultatif)
  Stalk/                        <- un dossier avec plusieurs vidéos = une série
    affiche.jpg
    Saison 1/
      Stalk S01E01.mp4
      Stalk S01E02.mp4
    Saison 2/
      Episode 1.mp4
```

**Les affiches arrivent toutes seules** : dès que tu mets un film ou une série dans le dossier,
FLIXORA PC cherche son affiche sur internet (iTunes, TVmaze, Wikipédia). Pour les séries, il prend
aussi l'image et le vrai nom de chaque épisode. Il faut juste que le PC ait internet.

- Mets le **vrai nom** du film ou de la série (ex : « Inception (2010) », « Stalk »), sinon il ne trouvera pas.
- Si l'affiche trouvée n'est pas la bonne, ou si tu veux la tienne : mets une image `affiche.jpg`
  dans le dossier du film ou de la série (ou une image avec le même nom que la vidéo). Ton image passe toujours en premier.
- Si rien n'est trouvé, FLIXORA prend une image de la vidéo (si **ffmpeg** est installé) ou fait une affiche à ses couleurs.

Format conseillé : **MP4 (H.264 + son AAC)**. Le MKV marche aussi sur la plupart des téléphones.

## 4. Relier le téléphone

1. Téléphone et PC sur le **même Wi-Fi**, programme PC ouvert.
2. Ouvre FLIXORA : ton PC apparaît tout seul. Appuie sur **Relier**.
3. Sur le PC, une fenêtre demande « Relier ce téléphone ? » : clique sur **Accepter**.

C'est tout : pas d'adresse, pas de code. Les films se copient tout seuls (une notification montre
l'avancement). Si l'adresse de ton PC change un jour, l'appli le retrouve toute seule.

Après ça, tout marche **sans réseau et PC éteint**. Quand tu remets des films dans le dossier,
ils arrivent sur le téléphone la prochaine fois que tu ouvres l'appli à la maison (ou bouton ⟳).

## 5. Regarder loin de chez toi (école, chez un pote…)

- Ce qui est **déjà copié** sur le téléphone marche partout, sans réseau, PC éteint.
- Pour regarder ce qui est **encore seulement sur ton PC** quand tu es loin :
  1. Installe **Tailscale** (gratuit) sur ton PC : bouton « Télécharger Tailscale » dans FLIXORA PC.
  2. Installe **Tailscale** sur ton téléphone (Play Store) et connecte-toi avec **le même compte**.
  3. À la maison, appuie une fois sur **Synchroniser** dans FLIXORA : l'appli retient l'adresse « de loin ».
  4. Ensuite, à l'école, laisse Tailscale allumé sur le téléphone : FLIXORA joint ton PC tout seul, à n'importe quelle distance.
     Il faut juste que ton PC reste **allumé** avec FLIXORA PC ouvert.
- En **données mobiles**, FLIXORA ne copie rien tout seul (pour ne pas vider ton forfait).
  Il te demande avant de copier, et te dit combien ça va prendre. Regarder un film depuis le PC
  en données mobiles utilise environ 1 à 3 Go par film.

## 6. Envoyer une vidéo du téléphone vers le PC

Bouton **+** en haut de l'appli → « Choisir des vidéos » → Film ou Épisodes d'une série → **Envoyer**.
La vidéo arrive directement dans « Mettez vos films et séries » sur le PC (allumé, FLIXORA PC ouvert).

## 7. Mises à jour

- **Téléphone** : quand une nouvelle version existe, un bandeau **Mise à jour** apparaît en haut. Appuie sur
  « Mettre à jour » et confirme. Tes films et ta progression sont gardés.
- **PC** : même chose, un bandeau **Mise à jour** apparaît en haut de FLIXORA PC. Un clic, il se met à jour et redémarre.

## 8. Protection

- La **clé de signature** de FLIXORA n'est pas dans le code : elle est cachée dans les secrets GitHub.
  Android refuse toute mise à jour qui n'est pas signée avec cette clé.
- Le **programme PC** vérifie la signature de chaque mise à jour avant de l'installer : un fichier modifié est refusé.
- Le dépôt est public (tout le monde peut **lire** le code) mais **personne ne peut le modifier** sans ton accord.

## 9. Rallumer le PC à distance (téléphone relais)

Pour regarder ce qui est sur ton PC alors qu'il est **éteint** et que tu n'es pas à la maison.

**Une seule fois, sur le PC :**
1. Le PC doit être branché à la box **avec un câble**.
2. Dans FLIXORA PC, clique sur **« Préparer le réveil à distance »** et accepte la fenêtre de Windows
   (ça active le réveil par le réseau et coupe le « démarrage rapide » de Windows, qui l'empêche).
3. Dans le **BIOS** : redémarre le PC et appuie sur **Suppr** ou **F2** au démarrage. Cherche
   **Wake on LAN**, **Power On By PCI-E** ou **Resume by LAN** et mets-le sur **Enabled**.
   Si tu vois **ErP** ou **EuP**, mets-le sur **Disabled**. Sauvegarde (souvent **F10**).
4. Coche **« Lancer FLIXORA PC au démarrage de Windows »** pour que tout redémarre tout seul.

**Une seule fois, sur le vieux téléphone (qui reste à la maison) :**
1. Installe FLIXORA et Tailscale (même compte), relie-le au PC (**Relier** → **Accepter**).
2. Dans FLIXORA → **Ma FLIXORA → Réglages**, active **« Ce téléphone reste à la maison comme relais »**.
3. Laisse-le branché au chargeur, sur le Wi-Fi, avec Tailscale allumé.

**Ensuite, depuis n'importe où :** si ton PC est éteint, FLIXORA affiche **« Ton PC est éteint ? → Allumer »**
(aussi dans **Ma FLIXORA → Allumer mon PC**). Le PC démarre et l'appli se reconnecte toute seule (1 à 3 minutes).

## Dans l'appli

- Reprend tout seul là où tu t'es arrêté (films et épisodes), rangée « Reprendre ».
- Épisode suivant automatique à la fin d'un épisode.
- Double tape à gauche ou à droite : −10 s / +10 s.
- Pas encore copié ? Tu peux quand même le lancer depuis le PC si tu es sur le Wi-Fi.
- Onglet « Sur le tél. » : ce qui est copié, et la place prise. Tu peux retirer un film du
  téléphone après l'avoir vu (il reste sur le PC).
