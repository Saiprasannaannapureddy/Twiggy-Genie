
import httpx
from getpass import getpass

email = input("Email: ")
password = getpass("Password: ")

client = httpx.Client()

login = client.post(
    "http://127.0.0.1:8000/auth/login",
    json={
        "email": email,
        "password": password
    }
)

print("Login status:", login.status_code)

if login.status_code != 200:
    print("Login failed:", login.text)
else:
    token = login.json().get("access_token")

    response = client.post(
        "http://127.0.0.1:8000/orders/advance/user_3cb373e3f9ce/5df03a1b-53c5-4e71-8374-f39af30835aa",
        headers={
            "Authorization": f"Bearer {token}"
        }
    )

    print("Advance status:", response.status_code)
    print("Response:", response.text)

client.close()
