# Coup90 – exécution automatique (agent planifié)
Aucune clé dans ce dépôt. APIFOOTBALL_KEY vient de l'environnement (prompt de la tâche).
1. `python3 auto.py already morning|evening` → code 0 = déjà fait : STOP.
2. `python3 auto.py plan morning|evening` → plan.json + scripts voix. Aucune vidéo dans plan.json → rapport + STOP.
3. Voix : ElevenLabs creative_generate_speech (voix JpY1JVZYl2cULQ6TRyVj, eleven_v4, flow YOhGrPfS5g0YkvdPwGss, generations_count 1), un appel par script (plan.json > scripts.<nom>.prompt), jamais de relance. Statut via creative_get_flow_run_status → status.json → `python3 auto.py voices status.json`.
4. `python3 auto.py build` (échec = STOP sans publier) ; regarder qa/*.png.
5. `python3 auto.py publish-plan`, `python3 auto.py push`, `python3 auto.py lint`.
6. Publier via Windsor selon publish.json, vérifier, envoyer plan.manual à l'utilisateur.
