# ZegCaisse sur Facebook : fabrication et publication

Page « zegos » (compte 1297483226781185). Deux vidéos par jour : 12 h conseil rapide, 19 h vidéo plus forte. Heure d'Abidjan = UTC.

## Fichiers
- `episodes.py` : les scripts (texte dit, sous-titre, action à l'image), titre, description, heure.
- `engine.html` : les trois modèles (ticket, quiz, histoire). `render.py` : synchronisation voix, images, son, export. `son.py` : musique et bruitages.
- `vo/` voix, `img/` vraies captures ZegCaisse, `videos/` vidéos finales, `calendrier.json` programme de publication.

## Publier une journée
`python3 publier.py jour` donne les vidéos du jour après contrôle des liens. Programmer chacune avec facebook_organic_create_video_post (title, description, video_url, scheduled_publish_time copiés tels quels). Vérifier avec list_scheduled_posts. Jamais deux fois la même.

## Créer un nouvel épisode
1. Écrire l'épisode dans `episodes.py` sur le modèle d'un existant. Vérifier chaque calcul à la main.
2. Voix ElevenLabs : Hugo 3Tp5mYhT9wrfnry9pzvV, eleven_multilingual_v2, generations_count 1, nombres en lettres, « Zègue-Caisse ». Récupérer l'audio avec creative_get_generations (preview_url), l'enregistrer dans `vo/<id>.mp3`.
3. `pip install playwright pillow numpy --break-system-packages` si besoin, puis `python3 render.py <id> apercu` : regarder `out/<id>.jpg` (rien de coupé, rien qui se chevauche, ticket en phase avec la voix).
4. `python3 render.py <id>`, copier `out/<id>.mp4` dans `videos/`, `python3 publier.py calendrier`, pousser la branche `zegcaisse`.

## Règles
- Accroche avec un chiffre dès la première image, 20 à 30 s, finir par une question. Pas de « commente, partage, like » : Facebook réduit la portée.
- Environ 6 vidéos sur 14 montrent l'application, les autres sont du conseil pur avec le logo à la fin.
- Point orange du Z en haut à droite. Captures nettes, jamais floutées, sans numéro de téléphone de client.
- Pas de prix ni d'essai gratuit dans les vidéos. Commerçants de détail et de gros seulement. Ne promettre aucune fonction non confirmée.
