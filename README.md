# Portail ITSM + stocks FSS — GLPI, agents IA et assistant connecté

Application web locale en français (Python 3, bibliothèque standard uniquement + SQLite) qui relie **GLPI** à un portail de services numériques pilote pour la Faculté des Sciences de Sfax :
tickets de support, gestion de stock par entité, agents IA qui s'entraident, et un assistant IA relié aux données du portail.
**Les données métier restent dans GLPI** (tickets, entités, consommables). SQLite ne garde que les comptes, les liens d'entités, les messages entre agents, les transferts, les journaux et les réglages.


## GitHub Pages — site public et limites backend

Le répertoire `site/` est une **présentation publique, statique et autonome** du projet. Le portail opérationnel est sous `static/` et le backend Python est `app.py`; ils ne sont pas exécutés ni hébergés par GitHub Pages. Cette séparation préserve le backend et la base GLPI/SQLite existants.

- **URL GitHub Pages configurée pour ce dépôt :** <https://abdeljalilabdeljalil494-wq.github.io/fss-glpi-project/>.
- Le workflow `.github/workflows/pages.yml` valide les chemins/assets, vérifie le JavaScript et publie directement `./site` comme artifact statique. Il s'exécute en validation sur les pull requests. Le déploiement ne s'effectue qu'après un push/merge sur `main`.
- `site/index.html` est la page canonique de l'artifact Actions. Le `index.html` à la racine est un miroir généré pour compatibilité tant que Pages utilise la publication legacy depuis la racine; ses ressources pointent vers `./site/assets/`. Vérifier ce miroir avec `python scripts/sync_legacy_pages_index.py --check`.
- **Réglage GitHub requis :** dans **Settings → Pages → Build and deployment**, sélectionner **GitHub Actions** (et non le déploiement direct de branche) afin que le workflow soit l'unique pipeline de publication. La racine legacy publie aussi le reste du dépôt; le mode Actions `./site` est préférable.
- Les références internes du site sont relatives (`./assets/...`) afin de fonctionner sous le préfixe de projet `/fss-glpi-project/`. Les sections utilisent des ancres HTML natives; aucune SPA ou réécriture serveur n'est requise. `site/404.html` fournit un retour en cas de chemin invalide.
- Avant le déploiement, exécuter localement `python scripts/check_pages.py --build-dir /tmp/fss-pages-site`. Le dossier produit ne contient que le site statique.

### Développement local

Le site Pages ne requiert ni framework frontend ni compilation; il utilise HTML, CSS et JavaScript natifs.

```bash
rm -rf /tmp/fss-pages-site
python scripts/check_pages.py --build-dir /tmp/fss-pages-site
python -m http.server 8000 --directory site
```

Ouvrir ensuite <http://127.0.0.1:8000/>. Cette commande sert uniquement le site de présentation. Le portail opérationnel et ses API se lancent séparément avec les instructions d'installation ci-dessous.

### Backend, connectivité et secrets

La présentation GitHub Pages **n'appelle pas le backend** et n'offre pas de connexion, d'administration, de gestion magasin, d'opérations de stock, de GLPI ou d'assistant IA. Les opérations réelles restent dans l'application Python existante; aucune donnée métier n'est remplacée par des données simulées dans le site Pages. Les illustrations/statistiques de la présentation sont décoratives et ne représentent pas l'état courant des stocks ou des tickets.

L'interface opérationnelle utilise par défaut des routes API same-origin (`/api/...`) et les cookies HttpOnly du backend. Les écrans admin et magasinier partagent maintenant le système de design FSS sombre forêt/lime sans changer leurs flux métier. Une URL API HTTPS peut être configurée dans `static/config.js` (variable publique `window.FSS_API_BASE_URL`, aucun secret); l'API accepte alors uniquement les origines exactes déclarées dans `CORS_ALLOWED_ORIGINS`, avec identifiants CORS et vérification CSRF conservée. Les cookies restent `SameSite=Strict` par défaut. `CROSS_SITE_COOKIE_AUTH=true` est une dérogation de production uniquement pour une architecture HTTPS cross-site explicitement approuvée; les navigateurs peuvent bloquer les cookies tiers. Préférer des domaines frontend/API de même site avec un reverse proxy HTTPS. Aucun domaine backend public n'a été fourni ou vérifié: la connexion distante n'est donc pas configurée ni revendiquée. Ne jamais ouvrir CORS à `*`, exposer un secret GLPI/IA/DB côté navigateur ou prétendre que GitHub Pages exécute le backend.

GitHub Pages ne peut héberger ni exécuter Python, SQLite, WAMP/GLPI, les sessions serveur ou les appels IA privés. Les données et comptes existants ne sont ni migrés ni modifiés par le déploiement du site statique. Le site vitrine demeure public; les fonctionnalités réelles nécessitent un backend privé ou publiquement joignable, sécurisé séparément. Voir [`docs/Frontend_Recovery_2026-12.md`](docs/Frontend_Recovery_2026-12.md) pour l'audit des modules conservés, le système de design et les limites non vérifiées de l'intégration distante.

## Structure du dépôt

```text
.
├── index.html                   # Miroir racine pour l'ancien mode Pages branch/root
├── .github/workflows/pages.yml  # Validation PR + déploiement Actions du seul répertoire site/
├── site/                        # Site vitrine statique GitHub Pages
│   └── assets/                  # CSS, JavaScript, illustrations
├── static/                      # Interface web de l'application Flask
├── app.py                       # Backend Python + API
├── tests/                       # Tests automatisés
├── docs/                        # Architecture, exploitation et rapports
├── scripts/                     # Sauvegardes et opérations
├── templates/                   # Modèles CSV
└── .env.example                 # Modèle de configuration sans secrets
```

## Fonctionnalités

| Domaine | Ce que l'application fait |
|---|---|
| **Tickets** | Liste, création **(type, urgence, catégorie GLPI, lieu)**, **détail avec suivi (commentaires)**, états GLPI (Nouveau, En cours, Planifié, En attente/bloqué, Résolu, Clos) changés par l'administrateur avec commentaire et **historique** (qui/quand/pourquoi). « Résolu » crée une solution GLPI. |
| **Stocks** | 7 entités enfants (STOCK-01 à 07) créées/liées dans GLPI. Quantités lues dans les **Consommables GLPI** : création d'article, entrée, sortie, modification, suppression (corbeille GLPI), alertes de seuil. |
| **Espace magasin** | **Page dédiée par département** (`/magasin`), séparée du portail administrateur : un magasinier y est redirigé à la connexion et ne voit que son stock. Articles avec entrée/sortie/modification, alertes, « à commander », journal, **échanges** avec les autres départements (demandes, propositions de transfert validées par l'administrateur, messages), **agent IA** du département, et **tickets** (création, suivi, commentaires). L'administrateur ouvre la même page pour n'importe quel département : `/magasin?stock=STOCK-02`. |
| **Tableau de bord** | Accueil : **« À traiter »** (tickets à prendre en charge, bloqués, transferts, articles critiques), tickets par état, activité récente. Stocks : KPI, articles à réapprovisionner, santé par stock, transferts en attente. |
| **Prévisions de stock** | Estimation des **jours restants** et de la **quantité à commander** à partir des sorties des 30 derniers jours (fenêtre minimale 7 jours, indicative), consommation par stock, **liste de commande exportable en CSV**. |
| **Journal et exports** | Journal des mouvements de stock (qui, quoi, quand), exports **CSV** (stock et journal, compatibles Excel, protégés contre l'injection de formules), journal d'activité administrateur. |
| **Agents IA** | Un agent par stock + un agent administrateur : ils lisent GLPI, s'écrivent, proposent des transferts. **Un humain approuve** (sauf petits transferts si l'option est activée, avec garde-fous). « Ronde » manuelle ou planifiée. |
| **Assistant IA** | Connecté au portail : lit vos tickets et votre stock (selon vos droits), aide au dépannage, **prépare** un ticket ou un changement d'état que vous confirmez d'un clic. Il ne modifie jamais rien seul. |
| **Comptes** | Rôles admin / technicien / utilisateur, rattachement à un stock et à un utilisateur GLPI, changement de mot de passe (« Mon compte »), gestion des comptes par l'administrateur. |
| **Exploitation** | Sauvegarde SQLite manuelle et **automatique toutes les 24 h** (14 copies), tests unitaires, `selftest.py` de bout en bout, `check_glpi.py` et `scripts/diagnose_ai.py` de diagnostic. |
| **Interface institutionnelle** | Système opérationnel partagé FSS Portal : forêt sombre, accents lime, navigation, boutons, formulaires, cartes, tableaux, états, modales et mise en page responsive; l'interface publique `site/` conserve son identité d'origine. |

## Performance, sécurité et fiabilité (V14) + intégrations (V15)
- Les migrations SQLite sont exécutées une seule fois par chemin de base de données, au lieu de relire le schéma à chaque requête HTTP.
- SQLite utilise WAL, le délai d’attente SQLite natif de 5 secondes et des index sur les mouvements, transferts, messages, tickets et utilisateurs.
- La session REST GLPI est réutilisée pendant `GLPI_SESSION_TTL` secondes (900 par défaut) et renouvelée automatiquement si GLPI répond `401`; chaque appel n'ouvre donc plus une session puis ne la ferme.
- Les listes paginées GLPI des articles et consommables sont mises en cache brièvement (`GLPI_READ_CACHE_TTL`, 8 secondes par défaut) et invalidées après toute écriture GLPI.
- Les calculs multi-magasins agrègent les consommables en un seul passage pour les sept stocks.
- Le rate limiter est protégé contre les accès concurrents et purge les clés expirées pour éviter une croissance mémoire sans limite.
- Le serveur borne le nombre de requêtes simultanées (`MAX_REQUEST_WORKERS`, 32 par défaut) pour éviter une création illimitée de threads sous charge; les appels GLPI/IA ont des délais configurables.
- Chaque réponse ajoute `X-Request-ID` et `Server-Timing`; les erreurs 5xx et les requêtes dépassant 1,5 seconde sont consignées côté serveur sans exposer la trace technique au navigateur.
- `/api/health` mesure la vivacité de l'application/SQLite; `/api/ready` exige en plus la configuration GLPI obligatoire. La readiness vérifie la configuration, pas la disponibilité réseau réelle de GLPI.
- Les réponses GLPI/IA sont limitées en taille (`GLPI_MAX_RESPONSE_BYTES=16777216`, `AI_MAX_RESPONSE_BYTES=2097152`) pour éviter qu'une réponse anormale ne consomme une mémoire excessive.
- Les nouveaux mots de passe sont limités à 12–200 caractères; les connexions inconnues suivent aussi un chemin PBKDF2 factice. Changer ou réinitialiser un mot de passe invalide immédiatement les anciennes sessions; la page se recharge pour imposer une nouvelle connexion.
- Le dernier administrateur ne peut pas être supprimé ni rétrogradé; ces contrôles se font dans une transaction SQLite `BEGIN IMMEDIATE`.
- Un transfert GLPI est exécuté comme une saga persistée par étapes. Si un échec survient après le début possible du débit, l'état devient `needs_review`; après redémarrage, les transferts restés `running` sont également bloqués pour vérification manuelle. L'administrateur doit comparer les deux stocks dans GLPI et documenter cette vérification avant de clôturer le dossier. Aucune relance automatique aveugle n'est proposée.
- Les écritures GLPI sont sérialisées avec le verrou des transferts au sein du processus; le tableau admin/magasinier signale les transferts à vérifier et les KPI les comptabilisent séparément des transferts en attente.
- Les entrées numériques rejettent explicitement les booléens Python (`true`/`false`), qui ne doivent pas être acceptés comme des quantités ou identifiants entiers.

Le cache de stock est volontairement court : il réduit les appels et le temps de réponse, mais une modification externe effectuée directement dans GLPI peut prendre jusqu'à `GLPI_READ_CACHE_TTL` secondes à apparaître dans le portail. Les opérations effectuées depuis le portail invalident immédiatement le cache.

**Limite de déploiement importante :** les sessions GLPI, le cache, le rate limiter et les verrous restent locaux au processus. Garder un seul processus applicatif tant qu'un cache/verrou partagé n'a pas été ajouté et validé; ne pas multiplier les workers WSGI pour les transferts de stock.

## Compatibilité des identifiants de test (V15)

- GLPI REST V1 accepte désormais un `User-Token` ou `GLPI_USERNAME` + `GLPI_PASSWORD` via HTTP Basic Auth. Le `App-Token` reste facultatif si la configuration du client API GLPI ne l'impose pas.
- Groq utilise `https://api.groq.com/openai/v1` et le modèle `openai/gpt-oss-20b`, avec les outils (function calling) du portail.
- Le fichier `.env.local-test` fourni séparément est réservé à un test local et n'est pas inclus dans l'archive ZIP. Il utilise `http://glpi.local` (configuration WAMP déjà employée) et des identifiants de test; ne pas l'utiliser en production.
- L'authentification Basic sur HTTP n'est pas chiffrée. En production, utiliser HTTPS et un compte GLPI dédié aux droits minimaux; remplacer le mot de passe par défaut `glpi` et créer une clé dédiée Groq après les essais.

## Architecture

```
Navigateur ──HTTPS/reverse proxy──> app.py (WSGI, threads) ──REST v1──> GLPI (apirest.php)
  static/*.html,css,js              │   └──Chat Completions──> fournisseur IA (Groq, Ollama…)
  site/ (Pages vitrine) séparé       └── SQLite (data/app.sqlite3): comptes, liens d'entités, journaux, transferts, réglages
```
Une seule application, aucune dépendance externe. Le serveur lit `.env` au démarrage. Un thread de fond exécute la ronde planifiée et la sauvegarde quotidienne.

## Installation (Windows)

Prérequis : Python 3.10+ et un GLPI avec l'API REST activée.

```cmd
cd C:\wamp64\www\fss-glpi-project
copy .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
notepad .env
python app.py
```
Collez le secret généré dans `APP_SECRET_KEY` puis ouvrez http://127.0.0.1:8000.

### Configuration `.env`

| Variable | Rôle |
|---|---|
| `APP_SECRET_KEY` | **Obligatoire**, 32 caractères minimum (signature des cookies). Le changer déconnecte tout le monde. |
| `APP_DB_PATH`, `HOST`, `PORT` | Base SQLite (défaut `data/app.sqlite3`), adresse (défaut `127.0.0.1`) et port (`8000`). |
| `ALLOW_ADMIN_SETUP` | `true` **uniquement** pour créer le premier administrateur, puis remettre `false`. |
| `GLPI_BASE_URL` | URL de GLPI **sans** `/apirest.php` (ex. `http://glpi.local`). |
| `GLPI_APP_TOKEN` | Facultatif, sauf si le client API GLPI l'exige. |
| `GLPI_USER_TOKEN` ou `GLPI_USERNAME` + `GLPI_PASSWORD` | Authentification GLPI REST V1 (préférer User-Token; Basic login/password uniquement pour test local sur HTTP). |
| `AI_BASE_URL=https://api.groq.com/openai/v1`, `AI_MODEL=openai/gpt-oss-20b` | Configuration Groq compatible Chat Completions et function calling (V15). |
| `GLPI_ALLOW_HTTP` | `true` pour autoriser `http://` vers un serveur interne (garder HTTPS en production). |
| `GLPI_VERIFY_TLS` | `false` pour un certificat auto-signé (test seulement). |
| `GLPI_PARENT_ENTITY_ID` | Entité parente sous laquelle créer les 7 stocks (`0` = racine). |
| `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL` | Fournisseur IA compatible Chat Completions **avec appel d'outils** (ex. Groq `https://api.groq.com/openai/v1`, Ollama `http://localhost:11434/v1`). Les 3 sont requis. |
| `APP_ENV` | `production` : cookies `Secure` + en-tête HSTS (nécessite HTTPS). |
| `TRUST_PROXY` | `true` derrière un reverse proxy local (Apache) : IP réelle des clients et contrôle d'origine corrects. |
| `CORS_ALLOWED_ORIGINS` | Liste exacte, séparée par virgules, des origines frontend autorisées (`https://portail.example.edu`); jamais `*`. |
| `CROSS_SITE_COOKIE_AUTH` | `true` uniquement en production si l'architecture cross-site HTTPS est explicitement approuvée; peut échouer si les cookies tiers sont bloqués. Par défaut les cookies restent `SameSite=Strict`. |
| `LOGIN_IP_LIMIT` | Tentatives de connexion par minute et par IP (défaut 30) ; 6 par minute et par compte **et par IP** en plus. |
| `LOGIN_ACCOUNT_LIMIT` | Plafond de tentatives par compte et par minute, toutes IP confondues (défaut 60) : stoppe le brute-force distribué sans qu'un inconnu puisse bloquer le vrai utilisateur. |
| `REQUEST_SOCKET_TIMEOUT`, `REQUEST_BODY_DEADLINE` | Anti-slowloris : durée maximale d'une lecture réseau (15 s) et de réception complète du corps d'une requête (20 s). |
| `HEALTH_DETAILS_PUBLIC` | `true` pour que `/api/health` et `/api/ready` détaillent l'état GLPI/IA aux anonymes (défaut : administrateurs seulement ; le code HTTP 200/503 reste public). |

### Configuration du frontend/API
Par défaut `static/config.js` laisse `window.FSS_API_BASE_URL` vide et le frontend utilise le backend same-origin. Pour une interface opérationnelle publiée séparément, définir cette variable sur l'origine HTTPS du backend (ex. `https://api.faculty.example.edu`, sans chemin), puis inscrire l'origine exacte du frontend dans `CORS_ALLOWED_ORIGINS` côté backend et déployer à nouveau. Le backend répond avec `Access-Control-Allow-Origin` nominatif et `Access-Control-Allow-Credentials`; les méthodes et en-têtes de prévol sont bornés. Les sessions admin et magasinier restent des cookies HttpOnly indépendants et SameSite Strict par défaut. Vérifier en staging HTTPS l'authentification, les cookies, CORS, logout et CSRF avant mise en service. La configuration actuelle ne contient **aucune URL publique de backend**; une URL de production ne peut pas être activée ni testée sans hébergement FSS approuvé.

### Configuration GLPI
1. *Configuration > Générale > API* : activer l'API REST et la connexion par jeton externe.
2. Dans *Clients de l'API* : régénérer l'**App-Token** et autoriser l'IP du serveur.
3. Dans le profil de l'utilisateur d'intégration : *Clé d'accès distante > API token*.
4. Vérifier : `python check_glpi.py` (chaque ligne doit être `[OK]`).

### Premier lancement
1. `ALLOW_ADMIN_SETUP=true`, lancer l'application, créer l'administrateur sur l'écran d'initialisation, puis remettre `false` et relancer.
2. *Administration > Comptes* : lier votre compte à votre **ID utilisateur GLPI** (ex. 2). Sans lui : pas de sorties de stock ni d'approbation.
3. *Administration > « Créer / synchroniser les 7 entités dans GLPI »*.
4. Créer un compte par magasinier (rôle Magasinier, stock, ID GLPI), éventuellement « Créer des articles de démonstration ».
5. Communiquer au magasinier l’adresse `http://127.0.0.1:8000/magasin/login` (adapter l’hôte/port au serveur).

## Rôles et droits

| | Administrateur | Magasinier / utilisateur |
|---|---|---|
| Tickets | tous ; change les états | les siens ; peut commenter |
| Stocks, articles, journal | tous les stocks | son stock uniquement |
| Page d'accueil | portail complet | **connexion dédiée** (`/magasin/login`) puis espace magasin (`/magasin`) |
| Agents | tous + agent ADMIN + ronde | son agent uniquement |
| Transferts | approuve / refuse | consulte ceux de son stock |
| Comptes, réglages, sauvegardes, journal d'activité | oui | non |

## Tests

```cmd
python -m unittest discover -s tests     :: tests automatisés (GLPI simulé, aucun accès réseau)
python app.py                            :: dans une fenêtre
python selftest.py                       :: dans une autre : test de bout en bout contre votre GLPI et votre IA
python check_glpi.py                     :: diagnostic de la connexion GLPI
python scripts/diagnose_ai.py             :: diagnostic du fournisseur IA
```
`selftest.py` demande confirmation avant chaque étape qui écrit dans GLPI et nettoie ses données de test (article, compte). Le ticket de test reste « Résolu » (GLPI ne permet pas de le supprimer par l'API).

## Sauvegarde et restauration
- *Administration > Sauvegardes* : « Sauvegarder maintenant ». Copies dans `data/backups/` (permissions restreintes), automatiques toutes les 24 h, 14 conservées.
- Restaurer : arrêter l'application, remplacer `data/app.sqlite3` par une copie, relancer. Sauvegardez aussi `.env`.
- La base contient les hachages des mots de passe : protégez le dossier `data/`.

## Sécurité
Mots de passe PBKDF2-SHA256 (310 000 itérations), cookies signés `HttpOnly` + `SameSite=Strict` (+ `Secure` en production), contrôle d'origine/CSRF, CORS fermé par défaut et limité à une liste d'origines exactes, limites de débit par IP **et par compte**, en-têtes de sécurité (CSP, `nosniff`, `X-Frame-Options`, HSTS en production) sur la page, les ressources statiques et l'API, validation stricte des entrées, journal d'audit. Les agents IA ne modifient jamais le stock seuls : ils lisent, écrivent et proposent ; les contenus venant de GLPI ou des messages sont traités comme non fiables.

**Avant d'ouvrir à d'autres utilisateurs, suivre `docs/Deploiement_FSS.md`** : sortir le projet du dossier `www` d'Apache (sinon `.env` et la base peuvent être téléchargeables), nouveaux jetons, reverse proxy **HTTPS**, service Windows, sauvegarde hors serveur testée, check-list de mise en service.

### Correctifs de la revue de sécurité (2026-12-06)
1. **Anti-slowloris** : délai de lecture par socket + échéance totale pour le corps (`REQUEST_SOCKET_TIMEOUT`, `REQUEST_BODY_DEADLINE`) ; l'en-tête `Server` ne révèle plus la version.
2. **Déconnexion réelle** : chaque session porte un `jti` ; `POST /api/auth/logout` le révoque côté serveur (table `revoked_sessions`), un cookie volé ne survit plus à la déconnexion.
3. **Pas de verrouillage par un tiers** : limite de 6 essais/min par (compte, IP) + plafond par compte (`LOGIN_ACCOUNT_LIMIT`).
4. Fichiers statiques inexistants ou invalides : 404 (plus de 500 ni de trace dans les logs).
5. **CSRF en profondeur** : `Content-Type: application/json` obligatoire sur POST/PUT/PATCH/DELETE (415 sinon) et rejet de `Sec-Fetch-Site: cross-site` sans `Origin`.
6. Noms d'utilisateur uniques sans tenir compte de la casse (`Alice` = `alice`), index SQLite `NOCASE`.
7. `/api/health` et `/api/ready` : les détails d'intégration sont réservés aux administrateurs.
8. Plafond quotidien des transferts auto-approuvés vérifié et réservé dans **une seule transaction** (plus de dépassement par requêtes concurrentes).
9. Sortie de stock vers un autre utilisateur : l'identifiant GLPI du destinataire doit exister et être actif.

Reste à votre charge : garder `auto_max_qty = 0` tant que le risque d'injection de prompt via les noms d'articles/messages n'est pas accepté, et placer l'application derrière un reverse proxy HTTPS (voir `docs/Deploiement_FSS.md`).

## Dépannage

| Message | Cause probable |
|---|---|
| `Set APP_SECRET_KEY…` | `.env` introuvable ou lancé depuis un autre dossier. |
| `GLPI is unreachable` / `resource not found` | Mauvaise `GLPI_BASE_URL` (ni `/apirest.php`, ni sous-dossier faux), nom non résolu. Lancer `check_glpi.py`. |
| `GLPI authentication failed` | App-Token / User-Token faux, API désactivée ou IP non autorisée. |
| `AI provider error: URL or model name not found` | Nom de modèle IA obsolète : le remplacer dans `AI_MODEL`. |
| `Rate limit reached` | Quota gratuit du fournisseur IA : attendre ou espacer les rondes. |
| Le modèle n'utilise pas les outils | Essayer un modèle plus grand (ex. `openai/gpt-oss-120b`). |
| `Your account needs a GLPI user id` | Lier le compte à un ID GLPI (Administration > Comptes). |
| « Résolu » ou « Clos » refusé | Règle de workflow GLPI : le message de GLPI s'affiche, passer par « Résolu » avant « Clos ». |

## Statut institutionnel et validation

Ce dépôt est un **projet pilote** et ne doit pas être présenté comme un service officiellement approuvé par la Faculté tant que l’administration n’a pas validé son usage, son hébergement, son identité visuelle, ses responsables, ses règles de traitement des données et son catalogue de services. Consulter `docs/Institutional_Readiness.md` pour la revue institutionnelle, les lacunes identifiées et les critères de mise en service.

L’assistant IA peut transmettre au fournisseur configuré les messages et les informations nécessaires à ses réponses. Une information de confidentialité est désormais affichée dans l’interface ; l’approbation du fournisseur et des catégories de données reste une décision institutionnelle.

## Limites connues
- La sortie de stock et le transfert enregistrent les unités comme « données à » un utilisateur GLPI (mécanisme natif des consommables).
- Les quantités sont calculées depuis les consommables GLPI, avec un snapshot court configurable (`GLPI_READ_CACHE_TTL`, 8 secondes par défaut) et une limite de pagination de 2 000 lignes par ressource.
- Pas de notifications par e-mail depuis le portail (utiliser les notifications GLPI).
- Pas de mode sombre ni de multilingue.

Les documents du dossier `docs/` décrivent la conception initiale ; ce README fait foi pour l'état actuel.


### Isolation des espaces magasin (V5)
Chaque magasinier doit avoir son propre compte et être affecté à un seul magasin (`STOCK-01` à `STOCK-07`). Après connexion, il est automatiquement dirigé vers `/magasin`. Les données de stock, mouvements, indicateurs et exports sont filtrés et contrôlés côté serveur selon cette affectation. Seul l'administrateur conserve la vue globale des sept magasins. Voir `docs/Institutional_Readiness.md`.


## V8 — Espace magasinier

- L’interface magasinier conserve les onglets Ressources, Échanges, Assistant IA et Mes tickets.
- Le compte magasinier reste limité à son `stock_entity_code`; les sélecteurs multi-magasins et le portail admin restent réservés à l’administrateur.
- Les actions sensibles d’administration (gestion des comptes, suppression d’articles, vue globale et ronde IA) restent protégées côté serveur.


## Magasinier workspace — V9

The magasinier workspace uses a dedicated green/navy institutional interface, with a responsive sidebar, operational overview, quick stock-entry action and a direct entry point to the existing AI stock agent. This is a presentation-layer update: existing authentication, seven-store isolation, GLPI stock operations, exchange workflow, ticket access and AI backend are preserved. The AI agent remains subject to the configured `AI_BASE_URL`, `AI_MODEL` and `AI_API_KEY` settings in `.env`.

Run the application using the existing deployment instructions. After signing in with a magasinier account, open `/magasin`. The page only displays the store associated with that account.
