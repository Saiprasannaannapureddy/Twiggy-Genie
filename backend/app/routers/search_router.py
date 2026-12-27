
from fastapi import APIRouter

from backend.app.services.catalog_service import dishes, restaurants

router = APIRouter(
    prefix="/search",
    tags=["Search"]
)


@router.get("/dishes")
def search_dishes(
    name: str = None,
    city: str = None,
    restaurant_id: str = None,
    veg_type: str = None,
    max_price: float = None,
    min_rating: float = None,
    jain_friendly: bool = None,
    max_spice_level: int = None
):
    results = dishes

    if name:
        results = [
            dish for dish in results
            if name.lower() in dish["name"].lower()
        ]

    if restaurant_id:
        results = [
            dish for dish in results
            if dish["restaurant_id"] == restaurant_id
        ]

    if city:
        city_restaurant_ids = {
            restaurant["id"]
            for restaurant in restaurants
            if restaurant["city"].lower() == city.lower()
        }

        results = [
            dish for dish in results
            if dish["restaurant_id"] in city_restaurant_ids
        ]

    if veg_type:
        results = [
            dish for dish in results
            if dish["veg_type"].lower() == veg_type.lower()
        ]

    if max_price is not None:
        results = [
            dish for dish in results
            if dish["price"] <= max_price
        ]

    if min_rating is not None:
        results = [
            dish for dish in results
            if dish["rating"] >= min_rating
        ]

    if jain_friendly is not None:
        results = [
            dish for dish in results
            if dish["jain_friendly"] == jain_friendly
        ]

    if max_spice_level is not None:
        results = [
            dish for dish in results
            if dish["spice_level"] <= max_spice_level
        ]

    return {
        "total_results": len(results),
        "dishes": results
    }
