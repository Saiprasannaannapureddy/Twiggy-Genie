from fastapi import APIRouter
from backend.app.services.catalog_service import restaurants

router = APIRouter(
    prefix="/restaurants",
    tags=["Restaurants"]
)


@router.get("/")
def get_restaurants(
    city: str = None,
    cuisine: str = None,
    name: str = None
):
    results = restaurants

    if city:
        results = [
            restaurant for restaurant in results
            if restaurant["city"].lower() == city.lower()
        ]

    if cuisine:
        results = [
            restaurant for restaurant in results
            if cuisine.lower() in restaurant["cuisine"].lower()
        ]

    if name:
        results = [
            restaurant for restaurant in results
            if name.lower() in restaurant["name"].lower()
        ]

    return {
        "total_results": len(results),
        "restaurants": results
    }