# FLIXORA en ligne 24 h/24 (sans ton PC, gratuit)

FLIXORA Server tourne sur un serveur gratuit d'Oracle Cloud au lieu de ton PC.
Ton PC peut être éteint, et ta connexion n'est plus utilisée par ceux qui regardent.
Le site, l'APK et FLIXORA.exe ne changent pas : ils trouvent le serveur tout seuls grâce au bot Discord.

Place pour les films : environ **190 Go** (offre gratuite d'Oracle).

## 1. Créer le compte Oracle (une seule fois)

1. Va sur **cloud.oracle.com/free** → « Start for free ».
2. Région : **Germany Central (Frankfurt)** ou **Netherlands (Amsterdam)** (le plus près de la Belgique).
   ⚠️ On ne peut plus la changer après.
3. Oracle demande une carte bancaire pour vérifier que tu es une vraie personne. Tant que tu restes
   en « Free Tier » (ne clique jamais sur « Upgrade »), rien n'est payé.

## 2. Créer le serveur

1. Menu ☰ → **Compute → Instances → Create instance**.
2. **Image** : *Change image* → **Ubuntu** → la version la plus récente (pas « Minimal »).
3. **Shape** : *Change shape* → **Ampere** → `VM.Standard.A1.Flex` → **4 OCPU** et **24 Go** de mémoire.
   (C'est marqué « Always Free-eligible ».)
4. **SSH keys** : *Generate a key pair for me* → **Save private key** (garde ce fichier `.key`, sans lui tu ne peux plus entrer).
5. **Boot volume** : coche *Specify a custom boot volume size* → **200** Go.
6. **Create**. Note l'**adresse IP publique** quand elle apparaît.

Si Oracle dit *« Out of capacity »* : réessaie plus tard (souvent le soir ou tôt le matin), c'est fréquent.

## 3. Installer FLIXORA sur le serveur

Sur ton PC, ouvre **PowerShell** et connecte-toi (remplace le chemin de la clé et l'IP) :

```
ssh -i "C:\Users\TON_NOM\Downloads\ssh-key.key" ubuntu@ADRESSE_IP
```

(Réponds `yes` la première fois.) Puis colle cette ligne et appuie sur Entrée :

```
curl -fsSL https://raw.githubusercontent.com/matheo7-frz/FLIXORA/main/serveur-en-ligne/installer.sh | bash
```

Attends le message **« ✓ FLIXORA Server tourne »**. Tape `exit` pour sortir.

## 4. Envoyer tes réglages et tes films

D'abord **ferme FLIXORA Server sur ton PC** (clic droit sur l'icône → Quitter) et décoche
« Lancer au démarrage de Windows » : il ne faut pas deux serveurs FLIXORA en même temps.

Dans PowerShell sur ton PC (remplace les chemins) :

**Tes réglages** (comptes Discord, invités, progression, affiches, boutique) — depuis le dossier où se trouve `FLIXORA_PC.pyw` :

```
cd "C:\chemin\vers\le\dossier\de\FLIXORA_PC"
scp -i "C:\Users\TON_NOM\Downloads\ssh-key.key" -r flixora_config.json flixora_perso.json flixora_avis.json affiches flixora_boutique ubuntu@ADRESSE_IP:~/flixora/
```

(Si un de ces fichiers n'existe pas chez toi, enlève-le de la ligne.)

**Tes films et séries** (ça peut prendre des heures selon ta connexion, laisse tourner) :

```
scp -i "C:\Users\TON_NOM\Downloads\ssh-key.key" -r "C:\Users\TON_NOM\Mettez vos films et séries" ubuntu@ADRESSE_IP:~/
```

Puis redémarre FLIXORA sur le serveur :

```
ssh -i "C:\Users\TON_NOM\Downloads\ssh-key.key" ubuntu@ADRESSE_IP "sudo systemctl restart flixora"
```

## 5. Ajouter un film plus tard

```
scp -i "C:\Users\TON_NOM\Downloads\ssh-key.key" -r "C:\chemin\du\film ou de la série" "ubuntu@ADRESSE_IP:~/Mettez vos films et séries/"
```
FLIXORA le voit tout seul.

## Bon à savoir

- **Mises à jour** : toutes seules, vérifiées toutes les 5 minutes, installées quand personne ne regarde.
- **Redémarrage** : si le serveur ou FLIXORA plante, il redémarre tout seul.
- **Voir ce qu'il fait** : `ssh … ubuntu@ADRESSE_IP` puis `journalctl -u flixora -f` (Ctrl+C pour sortir).
- Oracle peut récupérer un serveur gratuit qui ne fait **rien du tout** pendant 7 jours. Avec des gens
  qui regardent des films, ça n'arrive normalement pas.
- Garde toujours une copie de tes films sur ta clé USB : si Oracle ferme le compte, tout ce qui est
  sur le serveur est perdu.
