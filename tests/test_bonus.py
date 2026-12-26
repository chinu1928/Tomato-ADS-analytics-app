from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_bonus_page():
    resp = client.get("/bonus")
    assert resp.status_code == 200
    html = resp.text
    assert "Payment Failure Anomaly Detector" in html
    assert "7.4.0" in html and "Kolkata" in html
    assert "Ad Billing &amp; Pacing Audit" in html
    assert "368" in html and "1,408" in html
    assert "Uncertainty-Aware Budget Optimiser" in html
    assert "All-India Weekly GMV Forecast" in html
    assert "Who Benefits Most?" in html
    assert "Decision it helps with:" in html
    print("PASSED: All 5 bonus features render cleanly on GET /bonus with decision callouts!")

if __name__ == "__main__":
    test_bonus_page()
