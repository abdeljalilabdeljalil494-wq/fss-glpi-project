# Audit de l'application FSS Portal et intégration GitHub Pages

**Date :** 7 décembre 2026
**Branche du changement Pages :** `arena/9fc90c7e-fss-glpi-project`
**Base :** `96434e5c06d60689a16412c14832fa23a082e390`

## Surfaces conservées

- `static/` + `app.py` : application opérationnelle Flask/WSGI, API, sessions, rôles, SQLite, GLPI et agents/assistant IA. La logique métier et les données ne sont pas remplacées par le site statique.
- `site/` : publication GitHub Pages statique. Sa page `/` est générée depuis le vrai shell frontend Flask (`static/index.html`) et ses scripts d'authentification existants; le formulaire appelle l'API Flask réelle. La vitrine antérieure est préservée sous `/presentation/`.
- Les routes Pages magasinier sont des copies statiques des vraies pages (`/magasin/`, `/magasin/login/`), elles aussi liées à l'API distante configurée.

## Génération et authentification Pages

`scripts/build_operational_pages.py` recopie les ressources opérationnelles, ajuste les chemins et produit une configuration publique avec préfixe `/fss-glpi-project`. L'origine API provient exclusivement de la variable de dépôt Actions `FSS_API_BASE_URL`; elle doit être HTTPS et une origine sans chemin ni identifiants. Elle n'est pas une clé secrète. Sans cette variable, l'interface réelle demeure visible, mais le client affiche une erreur explicite de backend non configuré et n'envoie aucune authentification vers une origine implicite.

Le formulaire d'initialisation du premier administrateur est omis de la page statique. Les politiques `ALLOW_ADMIN_SETUP` du backend ne sont pas modifiées. Une initialisation ne doit être activée que temporairement en environnement local/protégé, puis désactivée avant toute exposition publique.

Le backend distant doit être déployé et configuré séparément : TLS, base SQLite persistante, secret serveur, GLPI et IA côté serveur, CORS par origine exacte (`https://abdeljalilabdeljalil494-wq.github.io`) et stratégie de cookies sécurisée. Les cookies cross-site peuvent être bloqués; toute activation de `CROSS_SITE_COOKIE_AUTH` requiert une revue et un test de navigateur HTTPS. Aucun backend public/production n'a été fourni ou vérifié dans cette tâche; l'authentification à travers Pages n'est donc pas disponible tant que ce prérequis n'est pas rempli.

## Publication Pages

`.github/workflows/pages.yml` construit/vérifie `site/`, exécute les contrôles et téléverse uniquement `./site` dans l'artifact Pages. Le réglage actuel Pages du dépôt était en mode legacy branch/root. La tentative de bascule API vers GitHub Actions a échoué (HTTP 403 Resource not accessible by integration); un propriétaire/admin du dépôt doit régler **Settings → Pages → Build and deployment → Source → GitHub Actions**. Aucun déploiement n'est revendiqué comme effectué par ce changement.

## Fonctionnalités et données

L'application conserve les comptes PBKDF2, sessions, rôles admin/technicien/utilisateur/magasinier, opérations de stock, exports, tickets et suivi GLPI, séparation par stock et intégrations IA. Les appels sensibles et les clés restent côté backend. Les tests GLPI/IA du dépôt utilisent des simulations et ne certifient pas une instance institutionnelle. Aucun fichier de base métier n'a été migré ou modifié; l'ancienne prévisualisation locale utilisait un SQLite temporaire isolé sous `/tmp`, sans configuration de production.

## Vérification

La syntaxe JavaScript, le générateur Pages, la synchronisation des sources, la validation des liens/assets et la génération d'un artifact statique ont été vérifiés localement. `python -m unittest discover -s tests -v` : **104 tests réussis**. Vérifier également le run Actions et le site public après un push/déploiement réel.
