
import json
import uuid
from pathlib import Path

import httpx

from evaluate_genie import (
    PROJECT_ROOT,
    DATASET_PATH,
    TEST_PASSWORD,
    load_json,
    normalize_diet
)

BASE_URL = "http://127.0.0.1:8000"

FAILED_SCENARIOS = [
    5, 7, 13, 15, 17, 20, 22, 27, 29, 33, 34
]


def create_diagnostic_user(client, scenario):
    profile = scenario["profile"]

    email = (
        f"twiggy_diag_{scenario['id']}_"
        f"{uuid.uuid4().hex[:8]}@example.com"
    )

    budget = float(profile.get("budget", 2500))

    signup_response = client.post(
        "/auth/signup",
        json={
            "name": f"Twiggy Diagnostic {scenario['id']}",
            "email": email,
            "password": TEST_PASSWORD,
            "address": profile["city"],
            "diet": normalize_diet(profile["diet"]),
            "allergens": profile.get("allergens", []),
            "default_budget": budget
        }
    )

    signup_response.raise_for_status()

    login_response = client.post(
        "/auth/login",
        json={
            "email": email,
            "password": TEST_PASSWORD
        }
    )

    login_response.raise_for_status()

    login_data = login_response.json()

    return {
        "Authorization": (
            f"Bearer {login_data['access_token']}"
        )
    }


def main():
    scenarios = load_json(
        DATASET_PATH / "intents.json"
    )

    dishes_data = load_json(
        DATASET_PATH / "dishes.json"
    )

    print("\n========== GENIE DIAGNOSTICS ==========\n")

    with httpx.Client(
        base_url=BASE_URL,
        timeout=90.0
    ) as client:

        for scenario in scenarios:
            if scenario["id"] not in FAILED_SCENARIOS:
                continue

            print("\n" + "=" * 65)
            print("SCENARIO:", scenario["id"])
            print("USER MESSAGE:", scenario["text"])
            print("PROFILE:", json.dumps(
                scenario["profile"],
                ensure_ascii=False
            ))
            print("EXPECTED:", json.dumps(
                scenario["expect"],
                ensure_ascii=False
            ))

            try:
                headers = create_diagnostic_user(
                    client,
                    scenario
                )

                response = client.post(
                    "/genie/chat",
                    headers=headers,
                    json={
                        "message": scenario["text"]
                    }
                )

                print("\nHTTP STATUS:", response.status_code)

                response.raise_for_status()

                data = response.json()

                print("\nGENIE RESPONSE:")
                print(json.dumps(
                    data,
                    indent=4,
                    ensure_ascii=False
                ))

            except Exception as error:
                print("\nDIAGNOSTIC ERROR:", str(error))

    print("\n========== DIAGNOSTICS COMPLETE ==========")


if __name__ == "__main__":
    main()
