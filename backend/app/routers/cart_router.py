
import json

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.db_models import UserDB, CartDB
from backend.app.routers.auth_router import get_current_user
from backend.app.services.catalog_service import dish_lookup

router = APIRouter(
    prefix="/cart",
    tags=["Cart"]
)


def normalize_allergen(value):
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")

    aliases = {
        "peanuts": "peanut",
        "tree_nuts": "tree_nut"
    }

    return aliases.get(normalized, normalized)


def validate_dish_for_user(dish, user):
    user_allergens = {
        normalize_allergen(allergen)
        for allergen in json.loads(user.allergens or "[]")
    }

    dish_allergens = {
        normalize_allergen(allergen)
        for allergen in dish.get("allergens", [])
    }

    diet = user.diet.lower()
    veg_type = dish["veg_type"].lower()

    if diet == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=400,
            detail="This dish is not suitable for a vegetarian diet."
        )

    if diet == "jain":
        if veg_type != "veg" or not dish.get("jain_friendly", False):
            raise HTTPException(
                status_code=400,
                detail="This dish is not suitable for a Jain diet."
            )

    matched_allergens = user_allergens.intersection(dish_allergens)

    if matched_allergens:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "This dish contains allergens from your profile.",
                "blocked_allergens": sorted(matched_allergens)
            }
        )


def add_dish_to_user_cart(user, dish_id, quantity, db):
    if dish_id not in dish_lookup:
        raise HTTPException(status_code=404, detail="Dish not found")

    if quantity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be greater than zero"
        )

    dish = dish_lookup[dish_id]

    validate_dish_for_user(dish, user)

    cart_item = db.query(CartDB).filter(
        CartDB.user_id == user.user_id,
        CartDB.dish_id == dish_id
    ).first()

    if cart_item:
        cart_item.quantity += quantity
    else:
        cart_item = CartDB(
            user_id=user.user_id,
            dish_id=dish_id,
            quantity=quantity
        )
        db.add(cart_item)

    db.commit()
    db.refresh(cart_item)

    return {
        "message": "Dish added to cart successfully",
        "user_id": user.user_id,
        "dish_id": dish_id,
        "quantity": cart_item.quantity
    }


@router.post("/add")
def add_to_cart(
    user_id: str,
    dish_id: str,
    quantity: int = 1,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot modify another user's cart"
        )

    user = db.query(UserDB).filter(
        UserDB.user_id == user_id
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    result = add_dish_to_user_cart(user, dish_id, quantity, db)

    cart_items = db.query(CartDB).filter(
        CartDB.user_id == user_id
    ).all()

    result["cart"] = [
        {
            "dish_id": item.dish_id,
            "name": dish_lookup[item.dish_id]["name"],
            "price": dish_lookup[item.dish_id]["price"],
            "quantity": item.quantity
        }
        for item in cart_items
    ]

    return result


@router.post("/add-recommended")
def add_recommended_dish(
    dish_id: str,
    quantity: int = 1,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user = db.query(UserDB).filter(
        UserDB.user_id == current_user["user_id"]
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    return add_dish_to_user_cart(user, dish_id, quantity, db)


@router.get("/{user_id}")
def view_cart(
    user_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot access another user's cart"
        )

    user = db.query(UserDB).filter(
        UserDB.user_id == user_id
    ).first()

    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    cart_items = db.query(CartDB).filter(
        CartDB.user_id == user_id
    ).all()

    items = []

    for item in cart_items:
        dish = dish_lookup[item.dish_id]

        items.append({
            "dish_id": item.dish_id,
            "name": dish["name"],
            "price": dish["price"],
            "quantity": item.quantity
        })

    total_amount = sum(
        item["price"] * item["quantity"]
        for item in items
    )

    return {
        "user_id": user_id,
        "items": items,
        "total_amount": total_amount
    }


@router.delete("/remove")
def remove_from_cart(
    user_id: str,
    dish_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(
            status_code=403,
            detail="You cannot modify another user's cart"
        )

    cart_item = db.query(CartDB).filter(
        CartDB.user_id == user_id,
        CartDB.dish_id == dish_id
    ).first()

    if not cart_item:
        raise HTTPException(
            status_code=404,
            detail="Dish not found in cart"
        )

    db.delete(cart_item)
    db.commit()

    return {
        "message": "Dish removed from cart successfully",
        "dish_id": dish_id
    }
