# tests/test_service_negotiation.py
from app.services.negotiation import NegotiationInput, negotiate


def test_overlap_midpoint():
    params = NegotiationInput(
        buyer_offer=100.0, buyer_limit=150.0, seller_offer=120.0, seller_reserve=170.0, buyer_concession=0.2, seller_concession=0.2
    )
    out = negotiate(params)
    assert out.recommended_price == 135.0
    assert out.low == 120.0 and out.high == 150.0
    assert "Overlap detected" in " ".join(out.steps)


def test_no_overlap_concessions_buyer_below():
    # Buyer max below seller min; apply concessions
    params = NegotiationInput(
        buyer_offer=80.0, buyer_limit=90.0, seller_offer=100.0, seller_reserve=120.0, buyer_concession=0.25, seller_concession=0.25
    )
    out = negotiate(params)
    assert out.recommended_price is not None
    assert out.low <= out.high
    assert "No overlap" in " ".join(out.steps)
