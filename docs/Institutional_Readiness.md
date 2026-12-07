# FSS Portal — Institutional readiness review

**Review basis:** source archive `fss-glpi-project-apple-style-v3.zip` inspected on 2026-12-04, including `README.md`, `static/index.html`, `static/magasin.html`, `static/app.js`, `static/magasin.js`, `app.py`, `docs/Deploiement_FSS.md`, and the existing tests.

**Status:** technically promising pilot; not yet evidence of an institutionally approved or production-ready FSS service. The interface must not be presented as an officially endorsed channel until the Faculty authorizes the deployment, branding, data processing, support ownership, and operating procedures.

## 1. What is already implemented

- GLPI-backed ticket creation, listing, follow-up, and administrative status handling.
- Seven mapped stock entities, stock item operations, stock movements, CSV exports, alerts, and indicative consumption forecasts.
- Department-specific stock workspace and transfer proposals requiring human approval.
- Admin, technician, and user account roles; stock assignment; GLPI user association.
- Audit activity, backup operations, rate limiting, signed session cookies, security headers, and deployment guidance.
- AI assistant and stock agents with a human-confirmation boundary for sensitive changes.

The project README is the source for these implementation claims. They still require deployment-level verification against the target GLPI instance.

## 2. Gaps to close before institutional rollout

| Area | Current evidence / gap | Recommended institutional action |
|---|---|---|
| Authorization | App roles are `admin`, `technician`, `user`; stock access is linked to a stock entity. | Define an approved role matrix for students, teaching staff, administrative staff, technicians, stock managers, department heads, and central administrators. Map each group to GLPI profiles and entities; do not add labels without enforcing server-side rights. |
| Identity | Local accounts are linked to GLPI user IDs manually. | Prefer the university's approved identity provider (LDAP/AD/CAS/SSO) if available; otherwise document account creation, verification, recovery, and deactivation. |
| Service ownership | No approved service owner, support hours, escalation contacts, or service catalogue governance is evidenced in the source. | Assign an IT service owner; define support hours, priority matrix, escalation groups, categories, request catalogue, and responsibility boundaries. |
| SLA / notifications | The README says portal email notifications are not implemented and directs users to GLPI notifications. | Configure GLPI notifications and SLA rules; test acknowledgement, assignment, pending-user, resolution, overdue, and closure messages. Publish target response times only after approval. |
| Privacy / AI | Deployment documentation states that prompts and retrieved ticket/stock context may be sent to the configured AI provider. | Obtain institutional approval for the provider and data categories; document purpose, retention, hosting region, access, and opt-out. Prefer an institution-controlled/local model for confidential records. Keep AI disabled until approved if requirements are unknown. |
| Audit / records | App audit and movement logs exist; formal retention and export policy is not evidenced. | Define log retention, access, export, incident review, and record ownership with the institution. Protect audit logs against unauthorized modification. |
| Business continuity | SQLite backups are described; an off-host backup script exists. | Perform and record restore drills; define RPO/RTO, backup encryption, off-site ownership, and recovery responsibility. |
| Inventory governance | Seven stock entities are supported, but actual departments, storekeepers, item catalogue, thresholds, and approval delegation need institutional confirmation. | Validate the seven entities and naming convention with the administration; assign custodians; define stocktaking, issue/return, transfer, procurement, and disposal procedures. |
| Accessibility / languages | Current UI is French-first; README records no multilingual mode. | Validate French labels with staff; add Arabic and English only if requested and reviewed. Test keyboard navigation, screen readers, zoom, contrast, and narrow screens. |
| Branding | The project uses an `F` monogram and custom green theme; no approved logo asset or brand guide is included. | Replace the monogram only with the official FSS/University logo supplied or approved by the institution. Confirm exact green, typography, bilingual naming, and footer wording with communications/administration. |
| Production hosting | Deployment guide proposes HTTPS reverse proxy and moving the project outside Apache's public `www` tree. | Follow the deployment checklist, use a managed host and valid TLS, restrict network access, rotate tokens, monitor health, patch dependencies/OS, and complete a security review. |

## 3. Suggested service catalogue for a faculty IT portal

These are recommendations to validate with the Faculty; they are not claims that these services are currently configured.

1. **IT support:** workstation, account/access, network/Wi-Fi, printing, software, classroom/laboratory equipment, email, and audiovisual incidents.
2. **Access requests:** account creation, role changes, shared resources, laboratory access, and software permissions.
3. **Equipment lifecycle:** request, assignment, loan, return, repair, warranty, replacement, and disposal.
4. **Consumables:** stock issue, replenishment, inter-department transfer, stocktaking, and purchase request.
5. **Facilities / teaching support:** classroom equipment and lab incident routing, if the Faculty assigns these to the IT service.
6. **Knowledge base:** approved how-to guides, outage notices, FAQs, and service announcements.

For each catalogue item define: eligible requester, required fields, responsible group, priority/impact rules, approval step, expected response target, notification events, and closure criteria.

## 4. GLPI capabilities worth using before custom-building

The official GLPI documentation describes native modules for assets, assistance/tickets, management, tools, administration, setup, service catalogue, knowledge base, reservations, planning, notifications, and SLAs. Prefer configuring these native capabilities and linking them to the portal rather than duplicating them in custom code.

- Configure GLPI profiles, groups, entities, and rules as the authoritative access-control layer.
- Use GLPI's service catalogue/forms for consistent request intake where the installed GLPI version supports them.
- Use GLPI notifications and SLA rules for service commitments and operational alerts.
- Use the native inventory / GLPI Agent or supported inventory plugin for computers and network assets; the current custom stock feature focuses on consumables.
- Use the knowledge base for validated procedures and recurring fixes.

Version note: the GLPI Service Catalog reference retrieved for this review describes GLPI 11.0. Confirm the deployed GLPI version before following version-specific steps.

## 5. Institutional release gates

Do not announce this as the Faculty's official portal until all gates are signed off:

- [ ] Written approval from Faculty administration and the IT service owner.
- [ ] Approved logo, colors, naming, domain, and bilingual wording.
- [ ] Approved user groups, GLPI profiles, entity tree, and least-privilege access tests.
- [ ] Privacy / AI-provider review and published user notice.
- [ ] Service catalogue, priority matrix, escalation groups, SLA, and notification tests.
- [ ] HTTPS, secure hosting, secrets rotation, backups, restore drill, monitoring, and incident procedure.
- [ ] Acceptance testing with student, staff, technician, stock manager, and administrator accounts.
- [ ] Accessibility and responsive checks on supported browsers/devices.
- [ ] Operational handover, support ownership, training, and change-management procedure.

## 6. References consulted

- GLPI official modules: https://help.glpi-project.org/documentation/readme-1-1/navigation-modules
- GLPI official service catalogue: https://help.glpi-project.org/documentation/modules/assistance/service-catalog
- GLPI official assets: https://help.glpi-project.org/documentation/modules/assets
- GLPI official features (SLA, notifications, inventory, helpdesk): https://www.glpi-project.org/en/features/
- University of Sfax / Faculty listing: https://univ-sfax.tn/07_D08_Pr%C3%A9sentation_Us_VAn.pdf
- Faculty website listed by University of Sfax: https://www.fss.rnu.tn

External references are guidance for design and configuration. They do not prove that the Faculty has approved this particular application or its proposed processes.


## Isolation des sept magasins — version V5

Le portail dispose maintenant d'un espace magasinier individuel basé sur l'affectation `users.stock_entity_code` :

- Chaque compte magasinier doit être associé à exactement un code (`STOCK-01` à `STOCK-07`).
- Après authentification, un compte non administrateur affecté à un magasin est redirigé vers `/magasin`.
- L'espace affiche uniquement le magasin affecté ; les sélecteurs inter-magasins et les vues de coordination sont masqués pour ce profil.
- Les contrôles sont appliqués côté serveur : consultation des articles, mouvements, indicateurs, exports, demandes et propositions de transfert vérifient le magasin associé.
- La liste des départements renvoyée à un magasinier ne contient que son propre magasin. Les administrateurs conservent la vue globale.
- Un accès direct à `/magasin` sans session est redirigé vers la connexion.

**Configuration des comptes :** créer un compte distinct pour chaque magasinier depuis l'administration, lui attribuer le rôle utilisateur (ou technicien si nécessaire) et renseigner un seul `stock_entity_code`. Ne pas partager les identifiants entre magasins. Le compte administrateur reste réservé à la supervision globale.

**Limite fonctionnelle assumée :** les vues Échanges et Assistant IA inter-magasins sont masquées pour les magasiniers dans cette configuration stricte. Les transferts restent supervisés par l'administrateur. Les tickets personnels restent accessibles.
