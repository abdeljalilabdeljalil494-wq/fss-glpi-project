# Audit et remise en cohérence du frontend FSS Portal

**Date :** 7 décembre 2026\
**Branche de travail :** `arena/d9ee5596-fss-glpi-project`\
**Base auditée :** `9f0b13b5f7996f94232fe26a8ef05319db886e19`

## Conclusions de l'audit

Le dépôt n'est pas une vitrine statique qui aurait remplacé l'application. Il conserve deux surfaces distinctes :

- `site/` : vitrine publique statique servie par GitHub Pages. GitHub Pages ne lance ni Flask, ni SQLite, ni GLPI, ni l'intégration IA.
- `static/` + `app.py` : application opérationnelle, servie par Flask/WSGI. `static/index.html` porte l'espace authentifié admin/technicien/utilisateur; `static/magasin-login.html` et `static/magasin.html` constituent l'espace magasinier séparé.

L'historique a été approfondi et comparé au commit `dcd9784` (« FSS GLPI project (version complete) »). Les évolutions suivantes ont renforcé l'application au lieu de remplacer son backend : l'espace magasinier dédié (`static/magasin*.html/js`), la persistance/les opérations de stock, l'isolation des rôles, les intégrations GLPI/IA, les protections de session, les tests de sécurité et les déploiements. Les modifications présentes dans cette branche sont limitées au système visuel partagé, à la configuration API et à ses contrôles/documentation/tests; elles ne réécrivent pas la logique métier GLPI.

## Fonctionnalités opérationnelles conservées

- **Authentification et sessions :** mots de passe PBKDF2, cookies HttpOnly signés, révocation de session à la déconnexion, limitation des tentatives; cookies admin et magasinier indépendants.
- **Rôles et accès :** admin, technicien et utilisateur; espace magasin réservé à un compte utilisateur lié à un stock; autorisations vérifiées dans les routes serveur. Le test de séparation confirme qu'un cookie magasinier ne donne pas accès à l'administration et que l'espace `/magasin` non authentifié conduit à sa connexion dédiée.
- **Administration :** gestion des comptes, tickets, réglages, entités, sauvegardes, audit et approbation des transferts, selon les rôles.
- **Magasinier :** vue de stock, mouvements, alertes, prévisions, échanges/transferts avec validation, historique/export et agent de stock; périmètre limité à son stock.
- **GLPI réel :** API REST pour tickets, entités, consommables et mouvements. Les tests simulent GLPI; ils ne certifient pas la connectivité à une instance institutionnelle.
- **IA :** assistant et agents côté serveur avec permissions et confirmation humaine des actions sensibles. Les clés IA restent dans les variables serveur; aucun secret n'est placé dans la configuration frontend.
- **Données :** chemin SQLite serveur configuré par `APP_DB_PATH`, par défaut `data/app.sqlite3`. Aucun fichier SQLite/donnée métier n'est suivi dans ce checkout; aucune migration ni modification de base existante n'a été exécutée pendant cette tâche. Le serveur de prévisualisation a utilisé une base temporaire séparée sous `/tmp`.

## Changements de cette phase

1. Ajout de `static/fss-design-system.css` : tokens couleur/typo/rayons/états, formulaires, boutons, nav, cartes, tableaux, badges, dialogues, cartes KPI et ajustements mobiles. Le public `site/index.html` et son identité visuelle sont inchangés.
2. Application du thème FSS sombre forêt/lime aux écrans d'administration, de connexion magasinier et de gestion magasin; le balisage et les IDs utilisés par les scripts métier sont conservés.
3. Ajout de `static/config.js` : origine API publique configurable dans `window.FSS_API_BASE_URL`, vide par défaut pour garder le fonctionnement same-origin. La validation refuse les origines distantes HTTP et les URL comprenant identifiants/chemin.
4. Ajout d'un CORS facultatif côté WSGI basé sur une liste exacte `CORS_ALLOWED_ORIGINS`, prévol limité aux méthodes/en-têtes utilisés, identifiants nominatifs et extension CSP. Aucun wildcard n'est accepté. `SameSite=Strict` reste la règle; `CROSS_SITE_COOKIE_AUTH=true` est un opt-in production qui n'émet `SameSite=None; Secure` que pour une origine explicitement autorisée.
5. Documentation du déploiement et tests de non-régression, sans toucher à `index.html`, `site/index.html`, aux intégrations GLPI, ni aux fichiers de base.

## Limites de déploiement à traiter avant production

Aucun hôte HTTPS public pour Flask/WSGI et aucun GLPI/IA de test autorisé n'ont été communiqués. Le `apiBaseUrl` reste donc vide et aucune opération distante n'est revendiquée. Pour une mise en service : héberger Flask/WSGI avec TLS, reverse proxy, stockage SQLite persistant et sauvegardes; configurer une origine frontend précise dans `CORS_ALLOWED_ORIGINS`; renseigner `static/config.js`; tester les cookies, le prévol CORS, le CSRF et toutes les permissions en staging. Préférer un frontend et une API de même site HTTPS. Les cookies tiers peuvent être bloqués même avec l'option cross-site.

La vitrine `site/` reste l'expérience publique GitHub Pages; l'application opérationnelle est servie séparément sur un hébergement compatible Python. La présence d'un workflow Pages réussi ne démontre pas que le backend est hébergé.

## Vérification

- `python -m unittest discover -s tests -v` : **103 tests réussis** après cette phase.
- `node --check` pour les scripts opérationnels; compilation Python; validation HTML et `git diff --check` : réussis.
- Vérification HTTP locale de `/`, des styles/configs, de `/magasin/login`, de la redirection non authentifiée vers l'espace magasinier dédié et de `/api/health` : réussie.
- Les tests GLPI/IA sont simulés : la connectivité réelle et le comportement dans un environnement institutionnel restent à valider par les responsables FSS.
