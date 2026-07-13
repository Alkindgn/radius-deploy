# Déploiement configuration RADIUS sur switchs Cisco

Script Python permettant de déployer en masse une configuration RADIUS
(couplée à un projet Oxidized) sur un parc de switchs Cisco IOS, via Netmiko,
en multi-threading.

## Prérequis

```bash
pip install -r requirements.txt
```

Un fichier `inventory.json` (non versionné, voir `inventory.json.example`)
contenant la liste des équipements :

```json
[
  { "name": "SW-ACCESS-01", "ip": "192.168.1.10", "model": "ios" }
]
```

## Secrets & paramètres d'environnement

**Aucune valeur sensible ou spécifique à l'environnement n'est stockée dans le
code** (clé RADIUS, IP des serveurs, noms internes...). Tout est demandé de
façon interactive au lancement du script, avec des valeurs par défaut quand
c'est pertinent.

Chaque valeur peut aussi être fournie via une variable d'environnement, pour
automatiser le déploiement (CI/CD, cron) sans saisie manuelle :

| Variable                | Description                                  | Défaut si non fourni |
|--------------------------|-----------------------------------------------|-----------------------|
| `RADIUS_KEY`             | Clé partagée RADIUS (secret, jamais loggée)   | demandé en masqué     |
| `RADIUS_SERVER_NAME`     | Nom du serveur RADIUS                         | `NPS_windows`         |
| `RADIUS_SERVER_IP`       | IP du serveur RADIUS                          | demandé               |
| `RADIUS_AUTH_PORT`       | Port d'authentification                       | `1645`                |
| `RADIUS_ACCT_PORT`       | Port d'accounting                             | `1646`                |
| `AAA_GROUP_NAME`         | Nom du groupe AAA                             | `SRV_RADIUS`          |
| `OLD_SERVER_PRIVATE_IP`  | IP de l'ancien serveur privé à retirer        | demandé               |
| `RADIUS_DEADTIME`        | Deadtime en minutes                           | `1`                   |

### Option 1 — fichier `.env` (recommandé)

Copier le modèle fourni et le remplir avec vos vraies valeurs :

```bash
cp .env.example .env
nano .env   # ou tout autre éditeur
```

Le fichier `.env` est automatiquement chargé au lancement du script
(via `python-dotenv`) et **n'est jamais commité** (déjà présent dans
`.gitignore`). C'est la méthode la plus simple si vous relancez le script
plusieurs fois.

### Option 2 — export manuel dans le shell

```bash
export RADIUS_KEY="votre_cle_secrete"
export RADIUS_SERVER_IP="10.x.x.x"
export OLD_SERVER_PRIVATE_IP="192.168.x.x"
python3 modification_conf_sw.py
```

### Option 3 — saisie interactive

Sans `.env` ni variables exportées, le script pose simplement les questions
une à une dans le terminal (avec valeurs par défaut proposées entre
crochets).

Dans tous les cas, la clé RADIUS n'est jamais affichée à l'écran ni loguée.

## Utilisation

```bash
python3 modification_conf_sw.py
```

Le script demande le login/mot de passe admin, puis :
1. Charge l'inventaire (`inventory.json`, filtré sur `model == "ios"`)
2. Se connecte à chaque switch (jusqu'à 10 connexions en parallèle)
3. Applique le bloc de configuration RADIUS/AAA
4. Sauvegarde la config (`write memory`)
5. Affiche un rapport de succès/échecs

## Sécurité

- Ne jamais committer `inventory.json` réel ni de mots de passe/clés en dur.
- Le `.gitignore` fourni exclut déjà `inventory.json` et `.env`.
