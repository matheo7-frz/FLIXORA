# Bot Discord FLIXORA (24 h/24 sur Vercel)

Fait par math_0235. Aucun secret dans ce dossier : tout va dans les réglages de Vercel.

## Mise en ligne (une seule fois)

1. **Vercel** → Add New → Project → importe le dépôt `FLIXORA`.
   - *Root Directory* : `bot`
   - *Environment Variables* :
     - `DISCORD_TOKEN` : le jeton du bot (Discord Developer Portal → Bot → Reset Token)
     - `DISCORD_PUBLIC_KEY` : la « Public Key » (Developer Portal → General Information)
     - `FLIXORA_SECRET` : le « Secret du bot » de FLIXORA Server (Paramètres → Bot Discord → Copier)
   - Deploy.
2. **Discord Developer Portal** → General Information → *Interactions Endpoint URL* :
   `https://TON-PROJET.vercel.app/api/interactions` → Save.
3. Ouvre `https://TON-PROJET.vercel.app/api/setup?key=TON_SECRET` : rôle FLIXORA, salons privés et commandes créés.
4. Dans ton serveur Discord : Paramètres → Rôles → mets le rôle du bot **au-dessus** du rôle FLIXORA.
5. Dans le salon de ton choix : `/panneau`.
6. Dans FLIXORA Server : Paramètres → Bot Discord → coche « Bot 24 h/24 sur Vercel ».
