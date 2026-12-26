from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

r_ads = client.get("/ads")
assert r_ads.status_code == 200
assert "7,770,833.48" in r_ads.text
assert "5.11%" in r_ads.text
assert "5.22%" in r_ads.text
assert "3.11x" in r_ads.text
assert "0.48x" in r_ads.text
assert "Week 21 Kolkata Payment Outage" in r_ads.text

r_rest = client.get("/restaurant?restaurant_id=RCHE093")
assert r_rest.status_code == 200
assert "40,734.36" in r_rest.text
assert "Not all of these are extra orders" in r_rest.text
assert "Che Street Food Kitchen 93" in r_rest.text

print("PASSED: Both /ads and /restaurant dashboards render cleanly and match Step 8 totals!")
