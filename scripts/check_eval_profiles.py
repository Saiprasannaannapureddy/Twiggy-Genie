
import json
import httpx
from pathlib import Path

BASE_URL = "http://127.0.0.1:8000"
PASSWORD = "TwiggyEval@2026"

ROOT = Path(__file__).resolve().parents[1]

with open(ROOT / "dataset" / "twiggy_genie_v1" / "intents.json", encoding="utf-8") as file:
    intents = json.load(file)

scenario_ids = [3, 5, 6, 10, 12, 13, 15]

with httpx.Client(base_url=BASE_URL, timeout=30) as client:
    for scenario in intents:
        if scenario["id"] not in scenario_ids:
            continue

        email = f"twiggy_eval_{scenario['id']}@example.com"

        response = client.post(
            "/auth/login",
            json={
                "email": email,
                "password": PASSWORD
            }
        )

        print("\nScenario:", scenario["id"])
        print("Login status:", response.status_code)
        print("Expected profile:", scenario["profile"])

        if response.status_code != 200:
            print("Login failed:", response.text)
            continue

        login_data = response.json()
        token = login_data["access_token"]
        user_id = login_data["user_id"]

        profile_response = client.get(
            f"/auth/profile/{user_id}",
            headers={"Authorization": f"Bearer {token}"}
        )

        print("Profile status:", profile_response.status_code)
        print("Saved profile:", profile_response.text)
