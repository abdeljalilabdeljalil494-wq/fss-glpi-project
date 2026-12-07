# Portail ITSM + stocks FSS — GLPI, agents IA et assistant connecté

Application web française pour la Faculté des Sciences de Sfax : support, stocks départementaux, tickets, agents et assistant IA. Le backend Python/WSGI et SQLite conserve les comptes et les opérations secondaires; GLPI reste la source des tickets et consommables.

## GitHub Pages : connexion opérationnelle en page d'accueil

`site/index.html` est maintenant le frontend opérationnel réel dérivé de `static/index.html` : il présente les champs d'identifiant et de mot de passe et conserve le code JavaScript de connexion qui appelle l'API Flask existante. Ce n'est **pas** une authentification simulée. La vitrine est conservée séparément à `/presentation/`.

Le générateur `scripts/build_operational_pages.py` publie les pages `/`, `/magasin/` et `/magasin/login/`, copie les vrais fichiers frontend `static/` et ajuste les ressources au préfixe projet `/fss-glpi-project/`. Le workflow existant `.github/workflows/pages.yml` valide et déploie uniquement l'artifact `./site` avec GitHub Actions; il ne publie pas le backend Python. Après changement frontend, exécuter :

```bash
python scripts/build_operational_pages.py
python scripts/build_operational_pages.py --check
python scripts/check_pages.py --build-dir /tmp/fss-pages-site
```

Le déploiement Pages doit être réglé dans **Repository Settings → Pages → Build and deployment → Source → GitHub Actions**. L'API GitHub de cette session a refusé la mise à jour avec 403; si le réglage est encore « Deploy from a branch », le propriétaire doit effectuer le changement manuel. Ne pas réactiver une source branch/root concurrente.

### Backend requis pour l'authentification

GitHub Pages ne peut exécuter ni Flask, ni SQLite, ni GLPI, ni les secrets IA. `site/index.html` utilise les scripts d'authentification réels et cible le backend par `FSS_API_BASE_URL`, configuré comme **variable Actions publique** (Repository Settings → Secrets and variables → Actions → Variables). C'est une origine HTTPS, par exemple `https://api.faculty.example.edu`, pas une clé ou un secret. Si cette variable est vide, la page laisse visible le vrai formulaire mais échoue volontairement avec un message « backend non configuré »; aucune connexion ne sera prétendue réussie.

Aucune URL de backend public n'a été fournie ou vérifiée. Il faut d'abord déployer Flask/WSGI sur un hébergement compatible, avec TLS et base SQLite persistante; autoriser uniquement `https://abdeljalilabdeljalil494-wq.github.io` dans `CORS_ALLOWED_ORIGINS`; valider les prévols CORS et cookies `HttpOnly`/`Secure`. Pour Pages depuis `github.io`, l'API et le site sont cross-site : `CROSS_SITE_COOKIE_AUTH=true` n'est acceptable qu'en production HTTPS, après revue, et les navigateurs peuvent bloquer les cookies tiers. Préférer un domaine institutionnel frontend/API de même site. Ne jamais configurer CORS à `*`.

Le formulaire « Première installation » est retiré de la publication Pages. N'activer `ALLOW_ADMIN_SETUP=true` que dans un environnement local/protégé de première installation et remettre `false` avant toute exposition; ne pas publier un backend avec l'initialisation administrateur ouverte. La base temporaire `/tmp` de la prévisualisation Arena est vide et ne constitue pas une base de production. Ce checkout ne contient pas de fichier SQLite métier.

## Développement local

Pour lancer l'application complète sur un poste local, avec un `.env` valide et le backend accessible :

```bash
python app.py
```

Ouvrir `http://127.0.0.1:8000/`. Le premier administrateur se crée uniquement selon `ALLOW_ADMIN_SETUP` et les consignes de sécurité ci-dessous. Pour tester seulement l'artifact Pages, générer `site/` puis servir ce dossier statiquement; sans `FSS_API_BASE_URL`, la connexion indique que le backend n'est pas configuré.

## Structure

```text
.
├── .github/workflows/pages.yml  # Build / validation PR / déploiement Actions du seul site/
├── site/                        # Connexion Pages + vitrine /presentation/
│   └── assets/app/               # Copies générées des vrais fichiers static/
├── static/                      # Frontend opérationnel servi par Flask
├── app.py                       # API Python/WSGI et intégrations
├── data/app.sqlite3             # Données opérationnelles en local; non versionnées
├── scripts/build_operational_pages.py
├── tests/                       # Tests unitaires, sécurité, Pages et frontend
└── .env.example                 # Modèle de configuration sans secrets
```

## Fonctionnalités existantes

| Domaine | Fonctionnalités |
|---|---|
| **Authentification** | PBKDF2, sessions HttpOnly signées, logout révoquant la session, limitation des tentatives et rôles distincts. |
| **Administration** | Comptes, tickets GLPI, stocks, demandes, transferts/approbations, réglages, sauvegardes et audit. |
| **Magasinier** | Connexion et dashboard dédiés; articles, entrées/sorties, alertes, prévisions, journal/CSV, demandes/échanges et tickets. Accès limité par le backend au magasin affecté. |
| **GLPI** | Intégration REST réelle pour tickets, entités et consommables; GLPI demeure le système de référence. |
| **IA** | Assistant et agents via le backend; permissions et validations humaines conservées. Les clés restent uniquement côté serveur. |
| **Interface** | Système FSS Portal forêt sombre/lime partagé entre l'espace admin et les écrans magasinier; design vitrine disponible séparément. |

Les tests d'intégration du dépôt simulent GLPI et l'IA; ils ne prouvent pas la connectivité à une instance institutionnelle donnée. Aucun endpoint distant n'est configuré dans le dépôt.

## Configuration serveur

Copier `.env.example` vers `.env`, créer un `APP_SECRET_KEY` unique et configurer les services uniquement sur l'hôte Flask. Ne jamais versionner `.env`, une base de production, jetons GLPI ou clés IA.

| Variable | Rôle |
|---|---|
| `APP_SECRET_KEY` | Obligatoire, clé de signature longue et aléatoire. |
| `APP_DB_PATH` | SQLite persistante (défaut `data/app.sqlite3`). Sauvegarder avant toute migration/restauration. |
| `APP_ENV=production` | Cookies `Secure` et HSTS; nécessite HTTPS. |
| `ALLOW_ADMIN_SETUP` | `false` en production publique; temporairement `true` seulement en installation locale protégée. |
| `CORS_ALLOWED_ORIGINS` | Origines exactes séparées par virgules; jamais `*`. |
| `CROSS_SITE_COOKIE_AUTH` | Opt-in HTTPS production si le frontend distant exige des cookies cross-site; les cookies tiers peuvent être bloqués. |
| `GLPI_BASE_URL`, `GLPI_USER_TOKEN`, `GLPI_APP_TOKEN` | Intégration GLPI côté serveur uniquement. |
| `AI_BASE_URL`, `AI_API_KEY`, `AI_MODEL` | Fournisseur IA côté serveur uniquement. |

Les détails d'exploitation Windows/WAMP, reverse proxy TLS, sauvegardes/restauration et durcissement restent décrits dans `docs/Deploiement_FSS.md` et `docs/Deployment_and_Operations_Runbook.md`.

## Vérification

```bash
python -m unittest discover -s tests -v
node --check static/app.js
node --check static/agents.js
node --check static/magasin.js
node --check static/magasin-login.js
python scripts/build_operational_pages.py --check
python scripts/check_pages.py --build-dir /tmp/fss-pages-site
```

GitHub Pages ne rend que des fichiers statiques; le portail opérationnel complet exige un backend Python hébergé séparément et validé en staging.
