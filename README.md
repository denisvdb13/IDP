# IDP — Intelligent Document Processing

Outil de traitement intelligent de documents, inspiré de Paperbox et d'UiPath Document Understanding.

## Objectif

Automatiser le traitement de documents (factures, formulaires, etc.), parfois reçus en pièce jointe d'emails :

1. **Ingestion** : récupérer les emails et leurs pièces jointes (fichiers `.eml`, documents `.pdf`, `.txt`...) par import manuel ou dépôt dans l'inbox.
2. **Classification** : classer les documents selon des **types de documents configurables** (mots-clés par type).
3. **Extraction** : extraire les champs définis par le type de document, avec **suggestion automatique des champs** à partir de documents sources.
4. **Validation** : relecture humaine — accepter/refuser chaque champ suggéré, ajouter des champs manquants, puis valider ou rejeter l'extraction.

## Stack technique

- **Backend** : Python, FastAPI (`backend/`).
- **Frontend** : HTML/CSS/JS vanilla (`frontend/`), 3 onglets : Validation, Types de documents, Dépôt (inbox).
- **Stockage** : fichiers JSON locales (`data/`, non versionné).

## Démarrage

```bash
pip install -r backend/requirements.txt
uvicorn backend.app.main:app --reload
```

Puis ouvrir http://localhost:8000 dans un navigateur.

Variables d'environnement :

| Variable | Défaut | Description |
| --- | --- | --- |
| `IDP_DATA_DIR` | `./data` | Dossier de stockage (documents, types, extractions) |
| `IDP_INBOX_DIR` | `<data>/inbox` | Dossier surveillé pour le dépôt manuel |
| `IDP_INBOX_INTERVAL` | `5` | Intervalle de surveillance de l'inbox (secondes) |

## Dépôt manuel de documents (inbox)

Déposez simplement vos fichiers dans le dossier `data/inbox/` (onglet « Dépôt (inbox) » de l'interface pour voir le chemin) :

- L'outil surveille le dossier et traite **automatiquement** chaque nouveau fichier.
- Chaque document est **classifié** puis rattaché au **bon type de document (use case)** via les mots-clés — pas besoin de dossiers par use case.
- Un fichier modifié est retraité. Les formats supportés : `.eml`, `.pdf`, `.txt`, `.md`, `.csv`, `.json`, `.xml`, `.html`.
- Bouton **« Traiter maintenant »** pour forcer un passage sans attendre l'intervalle.

## Types de documents et suggestion de champs

Dans l'onglet **Types de documents**, la création d'un use case suit 5 étapes :

1. **Décrire le use case** : nom, prompt (description libre du use case, réutilisable pour un futur branchement LLM) et mots-clés de classification.
2. **Charger des documents types** : cochez un ou plusieurs documents représentatifs.
3. **Suggestions automatiques** : l'outil détecte les **champs candidats** (numéro, date, montants, email, téléphone, IBAN, SIRET, référence commande...) avec exemples et fréquence, et optionnellement les **mots-clés de classification** (case « incluant les mots-clés »).
4. **Validation humaine** : acceptez ou refusez chaque champ et chaque mot-clé suggéré, ajoutez des champs ou mots-clés manquants manuellement.
5. **Actions après validation** : configurez des actions exécutées automatiquement quand un document de ce use case est **validé** — export dossier en **JSON ou CSV** dans `data/exports/<type>/` (un fichier par document, réécrit à chaque validation). Chaque exécution est tracée dans le **journal des actions** visible dans l'onglet Validation.
6. **Test** : testez l'extraction sur un document avant d'enregistrer le use case.

L'onglet **Validation** s'inspire de la Validation Station d'UiPath Document Understanding :

- les champs extraits sont à gauche, le document à droite, et la sélection d'un champ **surligne sa valeur dans le document** ;
- chaque champ affiche une **confiance heuristique** : `élevée` (une seule occurrence dans le document), `moyenne` (plusieurs valeurs candidates), `à vérifier` (champ non trouvé) — un vrai score de confiance nécessitera un LLM ;
- **remplissage assisté** : sélectionnez du texte dans le document puis cliquez « Remplir le champ actif avec la sélection » pour corriger un champ sans le retaper.

Les types par défaut : Facture fournisseur, Commande, Relevé de compte, RH.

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
| GET/POST | `/api/document-types` | Lister / créer des types de documents |
| GET/PUT/DELETE | `/api/document-types/{id}` | Détail / modifier / supprimer un type |
| POST | `/api/document-types/suggest-fields` | Suggérer des champs (et optionnellement des mots-clés avec `with_classification=true`) à partir de documents sources |
| POST | `/api/document-types/test-extraction` | Tester une configuration d'extraction sans la sauvegarder |
| GET | `/api/actions` | Journal des actions exécutées (filtrable par `?document_id=`) |
| GET | `/api/inbox/status` | État de l'inbox (dossier, fichiers) |
| POST | `/api/inbox/process` | Forcer le traitement de l'inbox |

## Roadmap

- [x] Initialisation du repository
- [x] MVP : ingestion (.eml + pièces jointes, .pdf, .txt), classification, extraction, validation humaine
- [x] Types de documents configurables avec suggestion et validation des champs
- [x] Inbox surveillée avec routage automatique par type
- [x] Validation avancée : confiance heuristique par champ, surlignage et remplissage par sélection de texte
- [x] Règles métier & actions : export dossier JSON/CSV déclenché à la validation, avec journal d'exécution
- [ ] Brancher un LLM pour la classification et l'extraction (clé API via `.env`)
- [ ] Connexion à une boîte mail (IMAP)
- [ ] Export des données validées vers un système tiers
- [ ] API d'ingestion pour l'automatisation (dépôt via API au lieu du dossier)
