from fastapi import APIRouter, HTTPException
from backend.app.services.catalog_service import dishes, restaurant_lookup

router = APIRouter(
    prefix="/restaurants",
    tags=["Menu"]
)


@router.get("/{restaurant_id}/menu")
def get_menu(restaurant_id: str):
    if restaurant_id not in restaurant_lookup:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    restaurant_dishes = [
        dish for dish in dishes
        if dish["restaurant_id"] == restaurant_id
    ]

    return {
        "restaurant_id": restaurant_id,
        "restaurant_name": restaurant_lookup[restaurant_id]["name"],
        "total_dishes": len(restaurant_dishes),
        "menu": restaurant_dishes
    }