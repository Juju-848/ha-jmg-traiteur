<p align="center"><img src="docs/logo.png" width="128" alt="Logo JMG Traiteur"></p>

# JMG Traiteur pour Home Assistant

Intégration qui se connecte à ton compte sur le site de commande [commande.jmg-traiteur.com](https://commande.jmg-traiteur.com) et affiche dans Home Assistant :

- les **plats commandés** pour chaque jour des semaines proposées sur le site (repas du jour, de demain, et tous les jours suivants) ;
- les **calories** du repas du jour ;
- le **nombre de repas à payer** et le **montant dû**.

Elle remplace l'ancienne app AppDaemon `jmg_menu.py`.

> Intégration personnelle, non officielle, sans lien avec J.M.G. Traiteur. Elle lit les mêmes pages que ton navigateur ; si le site change, elle peut cesser de fonctionner.

## Installation (Marketplace)

1. Dans Home Assistant, ouvre le **Marketplace**, puis le menu ⋮ → **Ajouter grâce à un lien GitHub** (dépôt personnalisé, type *Intégration*).
2. Colle `https://github.com/Juju-848/ha-jmg-traiteur` et valide.
3. Ouvre **JMG Traiteur** dans le Marketplace et clique sur **Télécharger**.
4. **Redémarre** Home Assistant (Paramètres → ⋮ → Redémarrer).
5. **Paramètres → Appareils et services → Ajouter une intégration → JMG Traiteur**, puis saisis ton **identifiant** et ton **mot de passe** du site de commande.

<details><summary>Installation manuelle (sans Marketplace)</summary>

Copie le dossier `custom_components/jmg_traiteur` dans `/config/custom_components/` (via Samba ou Studio Code Server), redémarre, puis fais l'étape 5 ci-dessus.
</details>

### Identifiants
- Ils sont saisis **uniquement dans l'assistant d'installation** et enregistrés dans ton Home Assistant (comme pour toute intégration). Ils ne sont ni dans le code, ni dans ce dépôt.
- Le champ caché `mot_de_passe` du formulaire du site n'a pas à être saisi : c'est l'empreinte MD5 du mot de passe en majuscules, que l'intégration calcule comme le fait ton navigateur.
- Si tu changes ton mot de passe sur le site, Home Assistant affiche une notification **« Réauthentification requise »** : clique dessus et saisis le nouveau.
- Plusieurs comptes ? Ajoute l'intégration une 2ᵉ fois ; les entités du 2ᵉ compte finissent par `_2`.

### Options
**Configurer** sur l'intégration permet de choisir la fréquence de lecture du site (6 h par défaut, comme l'ancienne app).

## Entités créées

| Entité | État | Attributs utiles |
|---|---|---|
| `sensor.jmg_traiteur_repas_du_jour` | plats commandés aujourd'hui, ou « Pas de repas commandé » | date, commande, plats (liste), calories |
| `sensor.jmg_traiteur_repas_de_demain` | idem pour demain | date, commande, plats, calories |
| `sensor.jmg_traiteur_menus` | heure de la dernière lecture du site | une clé par jour `AAAA-MM-JJ` → date, commande, plats, calories ; prochain_repas |
| `sensor.jmg_traiteur_calories_du_jour` | kcal du repas du jour (0 sans commande) | |
| `sensor.jmg_traiteur_repas_a_payer` | nombre de livraisons dues | |
| `sensor.jmg_traiteur_montant_a_payer` | montant dû en € | |

### Bon à savoir
- Seuls les plats **cochés** (commandés) sur le site sont repris. Un jour affiché sans commande a `commande: false` et une liste `plats` vide.
- Les dates des jours sont tirées des dates de chaque semaine affichées sur le site (ex. « du 28/12 au 01/01 »), ce qui gère le passage d'année.
- Repas du jour et de demain basculent à minuit sans relire le site.
- Si le site est injoignable, les entités passent « indisponible » jusqu'à la lecture suivante.

### Depuis l'ancienne app AppDaemon
Les noms changent : `sensor.jmg_menus` → `sensor.jmg_traiteur_menus`, `sensor.jmg_nombre_repas_a_payer` → `sensor.jmg_traiteur_repas_a_payer`, `sensor.jmg_montant_a_payer` → `sensor.jmg_traiteur_montant_a_payer`, `sensor.jmg_calories_today` → `sensor.jmg_traiteur_calories_du_jour`. Les attributs par date de `sensor.jmg_traiteur_menus` gardent la même forme (`plats`, `calories`), avec en plus `commande` ; la date est en français et un jour sans commande a une liste `plats` vide (au lieu de « pas de repas commandé »).

## Carte de tableau de bord

<img src="docs/apercu_carte.png" width="640" alt="Aperçu de la carte sur PC"> <img src="docs/apercu_mobile.png" width="240" alt="Aperçu de la carte sur téléphone">

L'intégration installe elle-même la carte **« JMG Traiteur – Repas du midi »** (aucune ressource à ajouter) : **Modifier le tableau de bord → Ajouter une carte**, puis cherche « JMG ». Elle a un éditeur visuel et s'adapte au thème clair ou sombre et à la largeur de l'écran.

- **Repas du midi** : les plats du jour avec leurs calories. Après 14 h (réglable), la carte passe au prochain repas.
- **Les prochains jours** : un bandeau de jours (point vert = repas commandé). Clic sur un jour pour voir son menu ; sur grand écran, la liste détaillée s'affiche à côté.
- **Repas à payer** : nombre de livraisons dues et montant (clic : fiche du capteur).
- **Replié « prochains jours »** : seulement le bandeau des jours (et le montant dû). Un clic sur un jour déplie la carte complète sur ce jour ; un clic sur l'en-tête vert la replie.
- **Affichage simple** : une seule ligne (prochain repas et montant dû) qui se déplie au clic.

```yaml
type: custom:jmg-menu-card
```

Les options sont listées dans [`dashboard/carte_repas.yaml`](dashboard/carte_repas.yaml). Les icônes des plats (entrée, plat, accompagnement, laitage, dessert) sont devinées d'après leur nom, le site ne le précisant pas.

<details><summary>Carte Markdown (sans JavaScript)</summary>

**Modifier le tableau de bord → Ajouter une carte → Manuel**, puis colle :

```yaml
# Carte Markdown native : Modifier le tableau de bord → Ajouter une carte → Manuel, puis coller.
type: markdown
title: Menus JMG
content: |
  {% set p = 'sensor.jmg_traiteur_' %}
  {% set mois = ['janv.','févr.','mars','avr.','mai','juin','juil.','août','sept.','oct.','nov.','déc.'] %}
  {% set jours = ['Lun.','Mar.','Mer.','Jeu.','Ven.','Sam.','Dim.'] %}
  {% macro jour(d) %}{% set d = as_datetime(d) %}{{ jours[d.weekday()] }} {{ d.day }} {{ mois[d.month - 1] }}{% endmacro %}
  {% macro repas(e) %}{% set plats = state_attr(p ~ e, 'plats') %}{{ plats | join(' · ') if plats else '_Pas de repas commandé_' }}{% endmacro %}
  ## 🍽️ Aujourd'hui
  {{ repas('repas_du_jour') }}
  {%- set kcal = states(p ~ 'calories_du_jour') | int(0) %}{% if kcal %} <sub>({{ kcal }} kcal)</sub>{% endif %}

  **Demain :** {{ repas('repas_de_demain') }}

  {% set demain = (now() + timedelta(days=1)).date() | string %}
  {% set menus = states[p ~ 'menus'].attributes if states[p ~ 'menus'] else {} %}
  {% set suite = menus.items() | selectattr(0, 'match', '\\d{4}-\\d\\d-\\d\\d$') | selectattr(0, '>', demain) | list %}
  {% if suite %}
  | Jour | Menu |
  |:--|:--|
  {% for d, v in suite -%}
  | {{ jour(d) }} | {{ v.plats | join(' · ') if v.commande else '–' }} |
  {% endfor %}
  {% endif %}

  {% set n = states(p ~ 'repas_a_payer') | int(0) %}
  {% if n %}💶 **{{ n }} repas à payer** : {{ '%.2f' | format(states(p ~ 'montant_a_payer') | float(0)) | replace('.', ',') }} €{% else %}✅ Rien à payer{% endif %}
```

Le fichier est aussi dans [`dashboard/carte_menus.yaml`](dashboard/carte_menus.yaml). Si tes entités ont un autre préfixe (2ᵉ compte), change `sensor.jmg_traiteur_` à la 1ʳᵉ ligne.
</details>

## Tests

```bash
pip install -r requirements_test.txt
pytest
```
