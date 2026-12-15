# Contribuer à fileorg

Merci de l'intérêt que tu portes au projet !

## Mise en route

```bash
git clone https://github.com/<ton-compte>/fileorg.git
cd fileorg
python -m unittest discover -v
```

Aucune dépendance à installer : le projet n'utilise que la bibliothèque standard.

## Règles du jeu

1. Une fonctionnalité = un plan (liste de `Move`) calculé sans toucher au disque, puis exécuté par `engine.apply_moves`. C'est ce qui garantit l'aperçu et l'annulation.
2. Jamais d'écrasement de fichier : passe par `fsutil.unique_path` et `fsutil.safe_move`.
3. Toute nouvelle option doit avoir un test. Les tests utilisent des dossiers temporaires (voir `tests/helpers.py`).
4. Garde la compatibilité Python 3.9+.
5. Les messages destinés à l'utilisateur sont en français.

## Proposer une modification

1. Ouvre une issue pour discuter de l'idée (ou prends une issue « good first issue »).
2. Crée une branche, code, ajoute les tests.
3. Vérifie que `python -m unittest discover` passe, puis ouvre une pull request.
