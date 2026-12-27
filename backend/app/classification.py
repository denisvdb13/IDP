RULES = {
    "facture": [
        "facture",
        "invoice",
        "facturation",
        "montant total",
        "ttc",
        "siret",
        "échéance",
        "echeance",
    ],
    "commande": [
        "commande",
        "bon de commande",
        "purchase order",
        "livraison",
        "expédition",
        "expedition",
    ],
    "releve": ["relevé", "releve", "statement", "solde", "extrait de compte"],
    "rh": ["bulletin de paie", "contrat", "candidature", "cv", "paie"],
}

DEFAULT_LABEL = "non_classe"


def classify(text: str) -> tuple[str, list[str]]:
    lowered = text.lower()
    best_label = DEFAULT_LABEL
    best_matches: list[str] = []
    for label, keywords in RULES.items():
        matches = [kw for kw in keywords if kw in lowered]
        if len(matches) > len(best_matches):
            best_label = label
            best_matches = matches
    return best_label, best_matches
