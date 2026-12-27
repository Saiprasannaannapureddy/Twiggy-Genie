
from typing import Optional

import httpx

from mcp.server.mcpserver import MCPServer
from mcp.server.auth.provider import AccessToken, TokenVerifier
from mcp.server.auth.middleware.bearer_auth import BearerAuthBackend
from mcp.server.auth.middleware.auth_context import AuthContextMiddleware, get_access_token
from starlette.middleware.authentication import AuthenticationMiddleware

from backend.app.services.auth_service import verify_access_token

API_BASE_URL = "http://127.0.0.1:8000"


class TwiggyTokenVerifier(TokenVerifier):
    async def verify_token(self, token: str) -> Optional[AccessToken]:
        user_id = verify_access_token(token)

        if not user_id:
            return None

        return AccessToken(
            token=token,
            client_id="twiggy-genie-client",
            scopes=["user"],
            subject=user_id
        )


token_verifier = TwiggyTokenVerifier()

server = MCPServer(
    name="Twiggy Genie",
    title="Twiggy Genie Food Ordering",
    description="Authenticated food discovery and ordering tools",
    version="1.0.0"
)


def get_authenticated_user():
    access_token = get_access_token()

    if not access_token:
        raise ValueError("Authentication required")

    if not access_token.subject:
        raise ValueError("Authenticated user could not be identified")

    return access_token.subject, access_token.token


async def api_request(method, path, token=None, params=None):
    headers = {}

    if token:
        headers["Authorization"] = f"Bearer {token}"

    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.request(
            method,
            f"{API_BASE_URL}{path}",
            headers=headers,
            params=params
        )

    try:
        data = response.json()
    except ValueError:
        data = {"message": response.text}

    if response.is_error:
        return {
            "success": False,
            "status_code": response.status_code,
            "error": data
        }

    return data


@server.tool()
async def search_restaurants(
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    name: Optional[str] = None
) -> dict:
    params = {}

    if city:
        params["city"] = city
    if cuisine:
        params["cuisine"] = cuisine
    if name:
        params["name"] = name

    return await api_request("GET", "/restaurants/", params=params)


@server.tool()
async def get_menu(restaurant_id: str) -> dict:
    return await api_request("GET", f"/restaurants/{restaurant_id}/menu")


@server.tool()
async def add_to_cart(dish_id: str, quantity: int = 1) -> dict:
    user_id, token = get_authenticated_user()

    return await api_request(
        "POST",
        "/cart/add",
        token,
        {"user_id": user_id, "dish_id": dish_id, "quantity": quantity}
    )


@server.tool()
async def view_cart() -> dict:
    user_id, token = get_authenticated_user()
    return await api_request("GET", f"/cart/{user_id}", token)


@server.tool()
async def preview_order() -> dict:
    user_id, token = get_authenticated_user()
    return await api_request("POST", f"/orders/preview/{user_id}", token)


@server.tool()
async def place_order(
    confirmation_id: str,
    confirm_high_budget: bool = False
) -> dict:
    user_id, token = get_authenticated_user()

    return await api_request(
        "POST",
        f"/orders/place/{user_id}",
        token,
        {
            "confirmation_id": confirmation_id,
            "confirm_high_budget": confirm_high_budget
        }
    )


@server.tool()
async def track_order(order_id: str) -> dict:
    user_id, token = get_authenticated_user()
    return await api_request(
        "GET",
        f"/orders/track/{user_id}/{order_id}",
        token
    )


@server.tool()
async def cancel_order(order_id: str) -> dict:
    user_id, token = get_authenticated_user()
    return await api_request(
        "POST",
        f"/orders/cancel/{user_id}/{order_id}",
        token
    )


mcp_starlette_app = server.streamable_http_app(
    streamable_http_path="/",
    json_response=True
)


class RequireBearerTokenMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers", []))
        authorization = headers.get(b"authorization", b"").decode("utf-8")

        if not authorization.startswith("Bearer "):
            body = b'{"detail":"Bearer token required"}'

            await send({
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"www-authenticate", b"Bearer"),
                    (b"content-length", str(len(body)).encode())
                ]
            })
            await send({
                "type": "http.response.body",
                "body": body
            })
            return

        token = authorization[7:].strip()
        user_id = verify_access_token(token)

        if not user_id:
            body = b'{"detail":"Invalid or expired bearer token"}'

            await send({
                "type": "http.response.start",
                "status": 401,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"www-authenticate", b"Bearer"),
                    (b"content-length", str(len(body)).encode())
                ]
            })
            await send({
                "type": "http.response.body",
                "body": body
            })
            return

        await self.app(scope, receive, send)


authenticated_mcp_app = AuthenticationMiddleware(
    AuthContextMiddleware(mcp_starlette_app),
    backend=BearerAuthBackend(token_verifier)
)

mcp_app = RequireBearerTokenMiddleware(authenticated_mcp_app)
