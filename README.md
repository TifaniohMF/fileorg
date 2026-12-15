# fileorg

Un outil en ligne de commande pour **ranger, dédoublonner et renommer** tes fichiers, sans jamais prendre de risque.

Ton dossier Téléchargements est un chantier ? `fileorg` le trie en une commande, trouve les fichiers en double, renomme en lot, et **tout est annulable**.

- Aucune dépendance : uniquement la bibliothèque standard de Python (3.9+).
- Sûr par défaut : sans `--apply`, il affiche seulement ce qu'il ferait.
- Jamais d'écrasement : en cas de conflit de nom, le fichier devient `nom (1).ext`.
- Annulation : `fileorg undo` remet tout comme avant.

## Installation

```bash
git clone https://github.com/<ton-compte>/fileorg.git
cd fileorg
pip install .
```

Ensuite la commande `fileorg` est disponible. Sans installer, tu peux aussi lancer `python -m fileorg` depuis le dossier `src/`.

## Utilisation rapide

```bash
fileorg organize ~/Telechargements              # aperçu : rien n'est modifié
fileorg organize ~/Telechargements --apply      # on range pour de bon
fileorg undo ~/Telechargements                  # on annule si besoin
```

Exemple d'aperçu :

```text
  Rapport Final (v2).pdf  ->  Documents/Rapport Final (v2).pdf
  Vacances Été 2024.JPG  ->  Images/Vacances Été 2024.JPG
  archive.zip  ->  Archives/archive.zip
  script.py  ->  Code/script.py
  truc.xyz  ->  Autres/truc.xyz

Aperçu : 5 fichier(s) seraient déplacés. Rien n'a été modifié.
Relancez la même commande avec --apply pour l'exécuter.
```

## Les commandes

### `organize` : ranger un dossier

| Option | Effet |
|---|---|
| `--by type` (défaut) | Images, Documents, Archives, Code... selon l'extension |
| `--by date` | `2024/2024-03/` d'après la date de modification |
| `--by ext` | un dossier par extension (`PDF/`, `JPG/`...) |
| `-r`, `--recursive` | inclut les sous-dossiers |
| `--hidden` | inclut les fichiers cachés |
| `--config FICHIER.json` | tes propres catégories (voir plus bas) |
| `--apply` | exécute réellement |

### `dupes` : trouver les doublons

```bash
fileorg dupes ~/Documents                          # liste les doublons
fileorg dupes ~/Documents --action move --apply    # les range dans _Doublons/ (annulable)
fileorg dupes ~/Documents --action delete --apply  # les supprime (irréversible, confirmation demandée)
```

```text
Groupe 1 : 2 fichiers de 6 o (récupérable : 6 o)
  GARDER   Vacances Été 2024.JPG
  doublon  copie de vacances.jpg

1 groupe(s), 1 doublon(s), 6 o récupérables.
```

Comment c'est fait : les fichiers sont comparés par taille, puis par une empreinte des premiers 64 Ko, puis par SHA-256 complet. Deux fichiers ne sont donc déclarés identiques que si leur contenu l'est vraiment, et les gros fichiers uniques ne sont presque jamais lus en entier.

| Option | Effet |
|---|---|
| `--keep oldest\|newest\|shortest` | quel exemplaire garder (défaut : le plus ancien) |
| `--min-size OCTETS` | ignore les petits fichiers (les fichiers vides sont ignorés par défaut) |
| `--flat` | ne descend pas dans les sous-dossiers |
| `--yes` | pas de confirmation pour `delete` (obligatoire hors terminal interactif : script, tâche planifiée) |

### `rename` : renommer en lot

```bash
fileorg rename ~/Photos --slugify --apply
fileorg rename ~/Photos --pattern '*.jpg' --template '{date}_{n:03d}{ext}' --apply
fileorg rename ~/Docs --regex 'IMG_(\d+)' 'photo-\1' --apply
```

| Option | Effet |
|---|---|
| `--slugify` | `Relevé Été (v2).PDF` devient `releve-ete-v2.pdf` |
| `--lower` | tout en minuscules |
| `--prefix` / `--suffix` | texte ajouté avant le nom / avant l'extension |
| `--regex MOTIF REMPLACEMENT` | remplacement par expression régulière |
| `--template MODELE` | modèle libre, avec les champs `{stem}`, `{ext}`, `{n}`, `{date}`, `{parent}` |
| `--start N` | premier numéro pour `{n}` (défaut : 1) |
| `--pattern GLOB` | ne traite que les fichiers correspondants |

La numérotation `{n}` suit l'ordre alphabétique des fichiers traités.

### `undo` et `history`

```bash
fileorg history ~/Telechargements   # liste les opérations enregistrées
fileorg undo ~/Telechargements      # annule la dernière
```

Chaque opération est écrite dans `.fileorg_journal.json` à la racine du dossier traité (50 dernières conservées). `undo` restaure les fichiers, supprime les dossiers devenus vides, et ne remplace jamais un fichier qui aurait été créé entre-temps. Seul `dupes --action delete` n'est pas annulable.

## Catégories personnalisées

Crée un fichier JSON (voir `examples/categories.json`) :

```json
{
  "Factures": [".pdf"],
  "Photos": [".jpg", ".jpeg", ".png", ".heic"],
  "Cours": [".tex", ".ipynb"]
}
```

```bash
fileorg organize ~/Telechargements --config categories.json --apply
```

Les fichiers dont l'extension n'est dans aucune catégorie vont dans `Autres/`.

## Garanties de sécurité

- **Aperçu par défaut** : rien ne bouge sans `--apply`.
- **Pas d'écrasement** : la destination est toujours vérifiée, et les conflits entre fichiers du même lot sont résolus à l'avance.
- **Pas d'évasion** : les noms de catégories et les modèles de renommage ne peuvent pas contenir de `/` ni de `..`.
- **Liens symboliques ignorés**, ainsi que les liens physiques dans la détection de doublons (les supprimer ne libérerait aucun espace).
- Une erreur sur un fichier n'arrête pas les autres, et les déplacements réussis sont toujours journalisés.

## Développement

```bash
python -m unittest discover -v     # lance les tests (aucune installation requise)
```

```text
src/fileorg/
  cli.py          interface en ligne de commande (argparse)
  organizer.py    plan de tri par type / date / extension
  duplicates.py   détection de doublons par taille puis hachage
  renamer.py      renommage en lot
  engine.py       exécution des déplacements et annulation
  history.py      journal des opérations
  fsutil.py       parcours, noms uniques, déplacements sûrs
  categories.py   catégories par défaut et personnalisées
tests/            tests unitaires et de bout en bout
```

Le principe d'architecture : chaque commande **prépare un plan** (une liste de `Move`) sans toucher au disque, puis un seul moteur l'exécute et le journalise. C'est ce qui rend l'aperçu et l'annulation fiables.

## Idées pour contribuer

- Une commande `watch` qui range automatiquement un dossier dès qu'un fichier arrive.
- Des règles plus fines (par nom, par taille, par date) dans un fichier de configuration.
- Une option `--dedupe-similar-images` pour les photos quasi identiques.
- Une sortie `--json` pour brancher l'outil dans d'autres scripts.
- Tests sous Windows et macOS.

Voir [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

MIT, voir [LICENSE](LICENSE).
