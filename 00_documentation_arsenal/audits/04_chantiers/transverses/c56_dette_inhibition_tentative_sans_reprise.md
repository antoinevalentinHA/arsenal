# 🔁 ARSENAL — CHANTIER C56 · Résilience des intégrations — tentative inhibée sans reprise

## 📌 Statut

- **Ouvert (2026-12-27) — correctif déployé et chargé le 2026-12-28, non constaté en conditions réelles.** Ordonnancé par décision opérateur du 2026-12-27 (campagne d'autoguérison). Vérification bloquante du §8 acquise ; reste la vérification fonctionnelle, opportuniste.
- Dette identifiée le 2026-10-11 ; §1 à §3 conservés tels qu'écrits à cette date, complétés par le §5.
- **Identifiant global** : **C56** — attribué selon la règle de gouvernance du registre (plus grand identifiant existant + 1, après attribution de `C55`), unicité contrôlée sur le dépôt, le registre et l'historique des pull requests GitHub.
- **Domaine** : transverse — résilience des intégrations (contrat [`resilience_integrations.md`](../../../contrats/resilience_integrations.md) §5 invariants 8 et 11, §11).
- **Priorité** : P2 — défaut de reprise borné par le retour constaté, sans incident observé en conditions réelles.
- **Origine** : relevé pendant le diagnostic du chantier [C55](c55_rechargement_entrees_entry_id.md), **explicitement exclu de son périmètre** (arbitrage opérateur du 2026-10-11).

---

## 1. Constat d'origine (2026-10-11, lecture du code, non observé en conditions réelles)

Dans [`10_scripts/system/resilience_integration_recover.yaml`](../../../../10_scripts/system/resilience_integration_recover.yaml), les gardes **panne secteur** (`binary_sensor.panne_secteur_en_cours`) et **contexte WAN** (`wan_entity`, chaînes `cloud_wan`) arrêtent une tentative (`op: attempt`) **avant toute action**. C'est conforme aux invariants 8 et 11.

Lorsque la tentative ainsi inhibée provient de l'**expiration du timer de backoff** d'un épisode ouvert :

- le timer n'est pas réarmé ;
- le compteur reste supérieur à 0 ;
- le binaire de gel ou d'indisponibilité reste `on`, donc ne produit **aucune nouvelle transition**.

Les déclencheurs des automatisations de chaîne étant le gel, l'indisponibilité, l'expiration du backoff et le retour OK, **aucun déclencheur ne relance l'épisode à la levée de la garde**.

## 2. Conséquence

- Si l'intégration récupère d'elle-même à la levée de la garde (cas nominal attendu pour une coupure WAN ou secteur) : `retour_ok` referme l'épisode — **aucun effet**.
- Sinon : l'épisode reste ouvert **sans relance automatique** jusqu'au retour constaté, à une nouvelle transition des axes ou, après le lot 1 de C55, au prochain redémarrage de HA (reprise après stabilisation).

## 3. Ce qui n'était pas décidé à l'identification

- Le mécanisme de reprise à la levée d'une garde : déclencheur sur la retombée de `binary_sensor.panne_secteur_en_cours` ou de `binary_sensor.contexte_wan_indisponible`, ou réarmement du timer par le script au moment de l'inhibition.
- Son articulation avec le contrat `pannes/internet/30` (stabilisation du retour WAN) et avec la reprise après stabilisation introduite par C55.

## 4. Réveil

Décision opérateur d'ordonnancer, le 2026-12-27.

## 5. Constat élargi (2026-12-27)

Le défaut est **reproduit** dans le moteur Home Assistant 2026.10.4 chargé avec le YAML du dépôt (preuve simulée, pas terrain). Il touche **trois** tentatives, pas une :

| # | Tentative perdue | Suite avant correction |
|---|---|---|
| 1 | Expiration du backoff d'un épisode ouvert, sous garde (constat du §1) | Compteur > 0, timer inactif, aucune relance |
| 2 | **Premier** incident né sous la garde : l'axe passe à `on` pendant la coupure | Compteur à 0, timer inactif : aucun épisode n'est ouvert, l'UI ne montre rien en cours |
| 3 | **Reprise au démarrage** (R-RECOV-5) quand `panne_secteur_active` est encore latché | Une coupure assez longue pour arrêter HA perd la seule relance prévue après elle |

Le cas 2 est le plus courant : une coupure de plus de 5 minutes suffit, et c'est elle qui rend l'intégration indisponible. Le cas 3 infirme la borne du §2 : le « prochain redémarrage » ne relance pas toujours.

Périmètre : les 9 chaînes du script canon pour la garde secteur ; Netatmo et Overkiz seulement pour la garde WAN.

## 6. Solution retenue — report sous bail (R-RECOV-8)

La garde arme le timer de backoff de la chaîne pour 10 minutes, puis arrête le script. À l'expiration, l'incident est réévalué. Les gardes sont déplacées après le plafond et après la confirmation de l'incident : seule une tentative qui aurait eu lieu est reportée.

| Option | Verdict |
|---|---|
| **Réarmement du timer par le script** | **Retenue.** Un seul point de correction pour les 9 chaînes ; prolonge le bail existant (R-RECOV-4) ; le timer survit au redémarrage et aux rechargements ; vaut pour toute garde future |
| Déclencheur sur la retombée de chaque garde | Écartée : 9 automatisations à modifier, une transition par garde, transition perdue si elle survient pendant un arrêt ou un rechargement, tentative immédiate alors que l'équipement redémarre |
| Automatisation de rattrapage commune | Écartée : seconde chaîne d'action (invariant 4), appelant refusé par R-RECOV-7 |

**Articulation avec `pannes/internet/30`** : inchangée. `binary_sensor.contexte_wan_indisponible` porte déjà la stabilisation du retour WAN (`delay_off`) ; le report ne lit que ce binaire.

**Coût accepté** : une réévaluation sans action toutes les 10 minutes par chaîne en incident pendant la coupure ; « recovery en cours » est affiché pendant l'inhibition, ce qui est exact (épisode ouvert, tentative reportée).

**Bornes inchangées** : même backoff, même plafond, aucune action sous garde, un report ne compte pas comme tentative et ne notifie rien.

**Hors périmètre** : la chaîne Zigbee2MQTT (hors script canon, C60 lot 3), l'escalade iDiamant `10120000000030` (déclenchée par le compteur, que le report ne modifie pas).

## 7. Preuves

| Preuve | Nature | Résultat |
|---|---|---|
| Contrôle **R20** étendu (report sous bail, place des gardes, aucun autre effet) | statique | L'ancien script échoue ; le nouveau passe ; 7 mutations ajoutées au `--selftest`, toutes détectées |
| Banc Home Assistant 2026.10.4 : [`test_c56_report_inhibition.py`](../../../../tools/banc_ha/tests/test_c56_report_inhibition.py), 15 essais | simulée | Avant correction : 11 échecs. Après : 15 réussites. Les 4 essais déjà verts prouvent le nominal inchangé |

Le banc couvre les trois cas du §5, les gardes successives, le retour spontané, le plafond, l'absence d'incident, le rechargement et le redémarrage pendant un report, et une boucle fermée avec les capteurs réels du dépôt. Il **ne prouve pas** le comportement de l'installation : équipements, réseau et durées réelles sont simulés.

## 8. Déploiement et vérification terrain

- **Application** : mise à jour du clone runtime, puis `script.reload`. Aucun redémarrage, aucune entité nouvelle.
- **Condition** : déployer en même temps, ou après, la correction de la remise à zéro des chaînes sans axe de fraîcheur (SwitchBot BLE, `homekit_prise_control`). Sans elle, leur compteur ne revient pas à zéro : chaque coupure à retour tardif y ajoute une tentative, et la chaîne se bloque à la cinquième (simulé).
- **Vérification après déploiement (bloquante pour la clôture)** : `script.resilience_integration_recover` présent et sans erreur au journal après le rechargement. **Acquise le 2026-12-28** : configuration chargée identique au fichier, aucune erreur du script au journal.
- **Vérification fonctionnelle (opportuniste, non bloquante)** : à la prochaine coupure secteur ou WAN de plus de 5 minutes, le timer `*_reload_backoff` des chaînes touchées est actif pendant la garde, compteur à 0, sans notification ; après la levée, l'intégration est revenue seule ou relancée en 10 minutes au plus. La trace de l'automatisation de chaîne porte « Reporté : … ».
- **Retour arrière** : révoquer le commit, puis `script.reload`. Un timer encore armé expire sans effet nouveau.
