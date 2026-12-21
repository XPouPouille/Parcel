# Parcel

Version 1.0.0

Suivi de colis auto-hébergé : interroge périodiquement un compte [17track.net](https://www.17track.net) (compte gratuit classique, pas de clé API payante) via la librairie non-officielle [`pyseventeentrack`](https://github.com/shaiu/pyseventeentrack), affiche une interface web, et notifie sur Telegram à chaque changement de statut.

⚠️ Cette approche repose sur une API non officielle de 17track.net : elle peut casser sans préavis (voir les pannes signalées côté intégration Home Assistant). À considérer comme un outil perso, pas une solution garantie.

## Configuration

```bash
cp .env.example .env
```

Tout ce qui suit peut être mis dans `.env` avant le premier lancement, soit — plus simple — laissé vide et configuré après coup depuis la page **Réglages** de l'interface web (icône ⚙️ en haut à droite) :

- Identifiant / mot de passe d'un compte 17track.net classique (créez-en un gratuitement sur leur site). **Le mot de passe doit faire 16 caractères maximum**, sinon la connexion échoue avec cette API.
- Token d'un bot créé via [@BotFather](https://t.me/BotFather).
- Chat ID destinataire (le vôtre via [@userinfobot](https://t.me/userinfobot), ou celui d'un groupe).
- Fréquence de vérification automatique, en minutes (`POLL_INTERVAL_MINUTES`, 30 par défaut).

Ces valeurs sont stockées en base (`./data/parcel.db`) et prises en compte immédiatement, sans redémarrer le conteneur. Dans le formulaire, un champ laissé vide conserve la valeur déjà enregistrée (les mots de passe/tokens ne sont jamais réaffichés en clair).

`TRAEFIK_HOST` et `TRAEFIK_NETWORK` ne concernent que l'intégration Traefik (voir plus bas).

## Lancer

```bash
docker compose up -d --build
```

Aucun port n'est publié directement : l'accès se fait uniquement via Traefik (voir ci-dessous).

### Derrière Traefik

Le service est exposé exclusivement via Traefik, en HTTPS (`entrypoints=websecure`, `certresolver=letsencrypt`) sur `https://${TRAEFIK_HOST}` (à définir dans `.env`, voir `.env.example`). Pré-requis :

1. Un réseau Docker externe sur lequel tourne Traefik (`frontend` par défaut dans `.env.example` ; déjà existant si Traefik sert d'autres services, sinon `docker network create frontend`) ; son nom va dans `TRAEFIK_NETWORK`.
2. Un resolver Let's Encrypt nommé `letsencrypt` dans la config Traefik (sinon adapter `traefik.http.routers.parcel.tls.certresolver` dans `docker-compose.yml`).

## Fonctionnement

- Ajoutez un colis (numéro de suivi + nom optionnel) depuis la GUI : il est enregistré sur votre compte 17track puis suivi automatiquement.
- Le service interroge 17track à la fréquence configurée, compare le statut à la dernière valeur connue, et envoie un message Telegram si le statut ou le détail a changé.
- Le bouton "Vérifier maintenant" force une vérification immédiate.
- "Archiver" retire un colis du suivi (côté 17track et localement) sans le supprimer de l'historique.

Les données (SQLite) sont persistées dans `./data/`.
