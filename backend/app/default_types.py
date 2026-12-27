from .extraction import DETECTORS
from .models import DocumentType, FieldConfig
from .utils import utcnow


def _fields(*keys: str) -> list[FieldConfig]:
    return [
        FieldConfig(key=key, label=DETECTORS[key]["label"], pattern=DETECTORS[key]["pattern"])
        for key in keys
    ]


def default_types() -> list[DocumentType]:
    now = utcnow()
    definitions = [
        {
            "id": "facture",
            "name": "Facture fournisseur",
            "prompt": "Factures reçues de nos fournisseurs : extraire le numéro de facture, la date, le montant total TTC, la devise et l'email de contact.",
            "keywords": [
                "facture",
                "invoice",
                "facturation",
                "montant total",
                "ttc",
                "siret",
                "échéance",
                "echeance",
            ],
            "fields": _fields("numero", "date", "montant_total", "devise", "email"),
        },
        {
            "id": "commande",
            "name": "Commande",
            "prompt": "Bons de commande et confirmations de commande : extraire la référence de commande, la date, le montant total et l'email.",
            "keywords": [
                "commande",
                "bon de commande",
                "purchase order",
                "livraison",
                "expédition",
                "expedition",
            ],
            "fields": _fields("reference_commande", "date", "montant_total", "email"),
        },
        {
            "id": "releve",
            "name": "Relevé de compte",
            "prompt": "Relevés bancaires et extraits de compte : extraire la date et l'email de contact.",
            "keywords": ["relevé", "releve", "statement", "solde", "extrait de compte"],
            "fields": _fields("date", "email"),
        },
        {
            "id": "rh",
            "name": "RH",
            "prompt": "Documents resources humaines : bulletins de paie, contrats, candidatures. Extraire la date et l'email.",
            "keywords": ["bulletin de paie", "contrat", "candidature", "cv", "paie"],
            "fields": _fields("date", "email"),
        },
    ]
    return [
        DocumentType(**definition, created_at=now, updated_at=now)
        for definition in definitions
    ]
