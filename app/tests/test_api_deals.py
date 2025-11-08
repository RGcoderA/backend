# tests/test_api_deals.py
def test_deal_lifecycle_minimal(client):
    # Create buyer and seller
    buyer = client.post("/api/auth/register", params={"email": "buyer2@example.com", "password": "buyer123!"}).json()
    seller = client.post("/api/auth/register", params={"email": "seller2@example.com", "password": "seller123!" , "role": "seller"}).json()

    # Create deal
    payload = {
        "title": "Test Commodity",
        "description": "Sample description",
        "trade_type": "Agri",
        "country": "Canada",
        "currency": "CAD",
        "buyer_id": buyer["id"],
        "seller_id": seller["id"],
        "buyer_offer_min": 380.0,
        "buyer_limit_max": 420.0,
        "seller_offer_min_ask": 430.0,
        "seller_reserve_max_ask": 470.0,
    }
    r = client.post("/api/deals", json=payload)
    assert r.status_code == 200
    deal_id = r.json()["id"]

    # Negotiate
    rn = client.post(f"/api/deals/{deal_id}/negotiate", params={"buyer_concession": 0.2, "seller_concession": 0.2})
    assert rn.status_code == 200
    data = rn.json()
    assert data["recommended_price"] is not None
    assert data["low"] <= data["high"]

    # Message
    rm = client.post(f"/api/deals/{deal_id}/messages", params={"sender_id": buyer["id"], "body": "Hello"})
    assert rm.status_code == 200
    assert rm.json()["body"] == "Hello"

    # Close deal
    rc = client.post(f"/api/deals/{deal_id}/close", params={"final_price": data["recommended_price"]})
    assert rc.status_code == 200
    out = rc.json()
    assert out["commission"] > 0
    assert out["tx_status"] == "SUCCESS"
