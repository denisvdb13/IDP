from app.classification import classify


def test_facture():
    label, matches = classify("Veuillez trouver ci-jointe votre facture FCA-123. Montant total TTC.")
    assert label == "facture"
    assert "facture" in matches


def test_commande():
    label, _ = classify("Votre bon de commande a été expédiée. Livraison prévue vendredi.")
    assert label == "commande"


def test_non_classe():
    label, matches = classify("Bonjour, comment allez-vous ?")
    assert label == "non_classe"
    assert matches == []
