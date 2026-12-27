from app.classification import classify
from app.default_types import default_types


def test_facture():
    label, matches = classify(
        "Veuillez trouver ci-jointe votre facture FCA-123. Montant total TTC.",
        default_types(),
    )
    assert label == "facture"
    assert "facture" in matches


def test_commande():
    label, _ = classify(
        "Votre bon de commande a été expédiée. Livraison prévue vendredi.",
        default_types(),
    )
    assert label == "commande"


def test_non_classe():
    label, matches = classify("Bonjour, comment allez-vous ?", default_types())
    assert label == "non_classe"
    assert matches == []


def test_custom_type():
    from app.models import DocumentType
    from app.utils import utcnow

    custom = DocumentType(
        id="livraison",
        name="Bon de livraison",
        keywords=["bon de livraison"],
        fields=[],
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    label, matches = classify("Veuillez trouver le bon de livraison n°42.", [custom])
    assert label == "livraison"
    assert matches == ["bon de livraison"]
