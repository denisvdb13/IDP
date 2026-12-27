# IDP — Intelligent Document Processing

Outil de traitement intelligent de documents, inspiré de Paperbox et d'UiPath Document Understanding.

## Objectif

Automatiser le traitement de documents (factures, formulaires, etc.), parfois reçus en pièce jointe d'emails :

1. **Ingestion** : récupérer les emails et leurs pièces jointes (fichiers `.eml`, dossier de documents).
2. **Classification** : classer les emails / documents par type (facture fournisseur, commande, etc.).
3. **Extraction** : extraire les données clés des documents par IA (numéro, date, montant, tiers, TVA...).
4. **Validation** : soumettre l'extraction à une relecture humaine avant validation finale (Human-in-the-Loop).

## Fonctionnalités cibles

- [ ] Ingestion des emails et pièces jointes
- [ ] Classification automatique des emails / documents
- [ ] Extraction de données structurées par IA
- [ ] Interface de validation humaine (inspirée de `hitl-ui`)
- [ ] Export / renvoi des données validées vers un système tiers

## Architecture cible

- **Backend** : API d'ingestion, classification et extraction (appels à des modèles de LLM).
- **Frontend** : interface web légère de validation, dans l'esprit de `hitl-ui` (HTML/CSS/JS vanilla).
- **Stockage** : documents originaux + résultats d'extraction + statuts de validation.

## Roadmap

- [x] Initialisation du repository
- [ ] Définition du stack technique et de l'API
- [ ] MVP : ingestion de fichiers + extraction + validation
- [ ] Connexion à une boîte mail
- [ ] Export des données validées
