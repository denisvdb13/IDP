# IDP — Intelligent Document Processing

Outil de traitement intelligent de documents, inspiré de Paperbox et d'UiPath Document Understanding.

## Objectif

Automatiser le traitement de documents (factures, formulaires, etc.), parfois reçus en pièce jointe d'emails :

1. **Ingestion** : récupérer les emails et leurs pièces jointes (fichiers `.eml`, documents `.pdf`, `.txt`...).
2. **Classification** : classer les emails / documents par type (facture, commande, relevé, RH...).
3. **Extraction** : extraire les données clés (numéro, date, montant total, devise, email).
4. **Validation** : soumettre l'extraction à une relecture humaine avant validation finale (Human-in-the-Loop).

## Stack technique

- **Backend** : Python, FastAPI (`backend/`).
- **Frontend** : HTML/CSS/JS vanilla, dans l'esprit de `hitl-ui` (`frontend/`).
- **Stockage** : fichiers JSON locales (`data/`, non versionné).

## Démarrage

```bash
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

Puis ouvrir http://localhost:8000 dans un navigateur.

La variable d'environnement `IDP_DATA_DIR` permet de changer le dossier de stockage (défaut : `./data`).

## Tests

```bash
pip install pytest
python3 -m pytest tests -q
```

## API

| Méthode | Route | Description |
| --- | --- | --- |
| POST | `/api/documents` | Importer un fichier (.eml, .pdf, .txt...) : classification + extraction automatiques |
| GET | `/api/documents` | Liste des documents |
| GET | `/api/documents/{id}` | Détail d'un document |
| POST | `/api/documents/{id}/extract` | Relancer l'extraction |
| GET | `/api/extractions` | Liste des extractions (filtrable par `?status=`) |
| PUT | `/api/extractions/{id}` | Valider (`validated`) ou rejeter (`rejected`) avec les champs corrigés |
| GET | `/api/stats` | Statistiques |

## Roadmap

- [x] Initialisation du repository
- [x] MVP : ingestion (.eml + pièces jointes, .pdf, .txt), classification par règles, extraction par expressions régulières, interface de validation
- [ ] Brancher un LLM pour la classification et l'extraction (clé API via `.env`)
- [ ] Connexion à une boîte mail (IMAP)
- [ ] Export des données validées vers un système tiers
