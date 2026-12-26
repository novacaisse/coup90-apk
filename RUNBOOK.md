# Coup90, production automatique (nouveau style, sans voix off)
Dossier `v2/`. Aucune clé dans ce dépôt : APIFOOTBALL_KEY vient de l'environnement. (`auto.py` à la racine = fonctions communes de l'ancien pipeline ; ne plus l'exécuter seul.)
1. `cd v2 && python3 auto2.py run morning|evening` : choix, rendu, contrôles, publish.json. Code 10 = rien à faire. Autre code non nul = NE RIEN PUBLIER.
2. Relire chaque image QA avec Read.
3. `python3 auto2.py push` puis `python3 auto2.py lint` (doit afficher « Lint OK »).
4. Publier publish.json > items, vérifier, envoyer publish.json > manual.
Formats : quiz (8h), duel (13h), piège (18h, matchs du lendemain). Facebook = 1080x1350 (4:5) ; TikTok et YouTube = 1080x1920.
