
import uuid
import json
import math
import re
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.db_models import CartDB, OrderDB, ConfirmationDB
from backend.app.routers.auth_router import get_current_user
from backend.app.services.catalog_service import (
    dish_lookup,
    restaurant_lookup,
    restaurants
)

router = APIRouter(
    prefix="/orders",
    tags=["Orders"]
)

BUDGET_CONFIRMATION_LIMIT = 2000
AVERAGE_DELIVERY_SPEED_KMPH = 20
ROAD_DISTANCE_FACTOR = 1.3


def normalize_allergen(value):
    normalized = value.strip().lower().replace("-", "_").replace(" ", "_")

    aliases = {
        "peanuts": "peanut",
        "tree_nuts": "tree_nut"
    }

    return aliases.get(normalized, normalized)


def validate_dish_for_user(dish, user):
    diet = user["diet"].lower()
    veg_type = dish["veg_type"].lower()

    if diet == "veg" and veg_type != "veg":
        raise HTTPException(
            status_code=400,
            detail=f"{dish['name']} is not suitable for a vegetarian diet."
        )

    if diet == "jain":
        if veg_type != "veg" or not dish.get("jain_friendly", False):
            raise HTTPException(
                status_code=400,
                detail=f"{dish['name']} is not suitable for a Jain diet."
            )

    user_allergens = {
        normalize_allergen(allergen)
        for allergen in user.get("allergens", [])
    }

    dish_allergens = {
        normalize_allergen(allergen)
        for allergen in dish.get("allergens", [])
    }

    matched_allergens = user_allergens.intersection(dish_allergens)

    if matched_allergens:
        raise HTTPException(
            status_code=400,
            detail={
                "message": f"{dish['name']} contains allergens from your profile.",
                "blocked_allergens": sorted(matched_allergens)
            }
        )


def calculate_haversine_distance(lat1, lon1, lat2, lon2):
    earth_radius_km = 6371

    lat1 = math.radians(float(lat1))
    lon1 = math.radians(float(lon1))
    lat2 = math.radians(float(lat2))
    lon2 = math.radians(float(lon2))

    latitude_difference = lat2 - lat1
    longitude_difference = lon2 - lon1

    a = (
        math.sin(latitude_difference / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(longitude_difference / 2) ** 2
    )

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

    return earth_radius_km * c


def get_delivery_coordinates(address):
    if not address:
        raise HTTPException(
            status_code=400,
            detail="Please update your delivery address in your profile."
        )

    coordinate_match = re.search(
        r"(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)",
        address
    )

    if coordinate_match:
        latitude = float(coordinate_match.group(1))
        longitude = float(coordinate_match.group(2))

        if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
            raise HTTPException(
                status_code=400,
                detail="Invalid delivery coordinates in your address."
            )

        return latitude, longitude

    normalized_address = address.lower()

    matching_cities = [
        restaurant["city"]
        for restaurant in restaurants
        if restaurant["city"].lower() in normalized_address
    ]

    if not matching_cities:
        raise HTTPException(
            status_code=400,
            detail=(
                "Could not identify the delivery city from your profile address. "
                "Please update it with your city or GPS coordinates."
            )
        )

    city = max(matching_cities, key=len)

    city_restaurants = [
        restaurant for restaurant in restaurants
        if restaurant["city"].lower() == city.lower()
    ]

    latitude = sum(
        float(restaurant["lat"]) for restaurant in city_restaurants
    ) / len(city_restaurants)

    longitude = sum(
        float(restaurant["lng"]) for restaurant in city_restaurants
    ) / len(city_restaurants)

    return latitude, longitude


def calculate_delivery_estimate(restaurant, user_address):
    delivery_latitude, delivery_longitude = get_delivery_coordinates(
        user_address
    )

    straight_distance = calculate_haversine_distance(
        restaurant["lat"],
        restaurant["lng"],
        delivery_latitude,
        delivery_longitude
    )

    road_distance = straight_distance * ROAD_DISTANCE_FACTOR

    travel_time_minutes = math.ceil(
        (road_distance / AVERAGE_DELIVERY_SPEED_KMPH) * 60
    )

    travel_time_minutes = max(5, travel_time_minutes)

    return round(road_distance, 2), travel_time_minutes


@router.post("/preview/{user_id}")
def preview_order(
    user_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    cart_items = db.query(CartDB).filter(
        CartDB.user_id == user_id
    ).all()

    if not cart_items:
        raise HTTPException(status_code=400, detail="Your cart is empty")

    restaurant_ids = {
        dish_lookup[item.dish_id]["restaurant_id"]
        for item in cart_items
        if item.dish_id in dish_lookup
    }

    if len(restaurant_ids) != len({
        item.dish_id for item in cart_items
    }):
        if not restaurant_ids:
            raise HTTPException(
                status_code=400,
                detail="The dishes in your cart are no longer available."
            )

    if len(restaurant_ids) > 1:
        raise HTTPException(
            status_code=400,
            detail="Please order dishes from one restaurant at a time"
        )

    restaurant_id = next(iter(restaurant_ids))
    restaurant = restaurant_lookup[restaurant_id]

    if not restaurant["is_open"]:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed"
        )

    preview_items = []
    saved_items = []
    total_amount = 0
    estimated_prep_minutes = 0

    for item in cart_items:
        dish = dish_lookup.get(item.dish_id)

        if not dish:
            raise HTTPException(
                status_code=400,
                detail=f"Dish {item.dish_id} is no longer available."
            )

        validate_dish_for_user(dish, current_user)

        item_total = dish["price"] * item.quantity
        total_amount += item_total

        estimated_prep_minutes = max(
            estimated_prep_minutes,
            dish["prep_minutes"]
        )

        preview_items.append({
            "dish_id": item.dish_id,
            "name": dish["name"],
            "quantity": item.quantity,
            "price": dish["price"],
            "item_total": item_total
        })

        saved_items.append({
            "dish_id": item.dish_id,
            "quantity": item.quantity
        })

    user_address = current_user.get("address")

    delivery_distance_km, travel_time_minutes = (
        calculate_delivery_estimate(
            restaurant,
            user_address
        )
    )

    estimated_delivery_minutes = (
        estimated_prep_minutes + travel_time_minutes
    )

    confirmation_id = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=5)

    confirmation = ConfirmationDB(
        confirmation_id=confirmation_id,
        user_id=user_id,
        restaurant_id=restaurant_id,
        items=json.dumps(saved_items),
        total_amount=total_amount,
        expires_at=expires_at.isoformat()
    )

    db.add(confirmation)
    db.commit()

    requires_budget_confirmation = (
        total_amount > BUDGET_CONFIRMATION_LIMIT
    )

    return {
        "message": "Order preview created. Please review before confirming.",
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat(),
        "restaurant": restaurant["name"],
        "items": preview_items,
        "total_amount": total_amount,
        "delivery_distance_km": delivery_distance_km,
        "estimated_prep_minutes": estimated_prep_minutes,
        "estimated_travel_minutes": travel_time_minutes,
        "estimated_delivery_minutes": estimated_delivery_minutes,
        "requires_confirmation": True,
        "requires_budget_confirmation": requires_budget_confirmation,
        "budget_warning": (
            "Your order exceeds Rs. 2000. Please provide additional confirmation."
            if requires_budget_confirmation
            else None
        )
    }


@router.post("/place/{user_id}")
def place_order(
    user_id: str,
    confirmation_id: str,
    confirm_high_budget: bool = False,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    confirmation = db.query(ConfirmationDB).filter(
        ConfirmationDB.confirmation_id == confirmation_id
    ).first()

    if not confirmation:
        raise HTTPException(
            status_code=404,
            detail="Invalid confirmation ID"
        )

    if confirmation.user_id != user_id:
        raise HTTPException(
            status_code=403,
            detail="This confirmation ID does not belong to this user"
        )

    expiry_time = datetime.fromisoformat(confirmation.expires_at)

    if datetime.now(timezone.utc) > expiry_time:
        db.delete(confirmation)
        db.commit()

        raise HTTPException(
            status_code=400,
            detail="Confirmation has expired. Please preview your order again."
        )

    if confirmation.total_amount > BUDGET_CONFIRMATION_LIMIT:
        if not confirm_high_budget:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Your order exceeds Rs. 2000. "
                    "Please review the amount and explicitly confirm "
                    "by setting confirm_high_budget to true."
                )
            )

    saved_items = json.loads(confirmation.items)

    for item in saved_items:
        dish = dish_lookup.get(item["dish_id"])

        if not dish:
            raise HTTPException(
                status_code=400,
                detail="A dish in this order is no longer available."
            )

        validate_dish_for_user(dish, current_user)

    order_id = str(uuid.uuid4())

    order = OrderDB(
        order_id=order_id,
        user_id=user_id,
        restaurant_id=confirmation.restaurant_id,
        items=confirmation.items,
        total_amount=confirmation.total_amount,
        status="PLACED",
        created_at=datetime.now(timezone.utc).isoformat()
    )

    db.add(order)

    db.query(CartDB).filter(
        CartDB.user_id == user_id
    ).delete()

    db.delete(confirmation)

    db.commit()
    db.refresh(order)

    return {
        "message": "Order placed successfully!",
        "order": {
            "order_id": order.order_id,
            "user_id": order.user_id,
            "restaurant_id": order.restaurant_id,
            "items": json.loads(order.items),
            "total_amount": order.total_amount,
            "status": order.status,
            "created_at": order.created_at
        }
    }

@router.get("/history/{user_id}")
def get_order_history(
    user_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    orders = db.query(OrderDB).filter(
        OrderDB.user_id == user_id
    ).order_by(
        OrderDB.created_at.desc()
    ).all()

    return {
        "total_orders": len(orders),
        "orders": [
            {
                "order_id": order.order_id,
                "restaurant_id": order.restaurant_id,
                "items": json.loads(order.items),
                "total_amount": order.total_amount,
                "status": order.status,
                "created_at": order.created_at
            }
            for order in orders
        ]
    }
@router.get("/track/{user_id}/{order_id}")
def track_order(
    user_id: str,
    order_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    order = db.query(OrderDB).filter(
        OrderDB.order_id == order_id,
        OrderDB.user_id == user_id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return {
        "message": "Order details retrieved successfully",
        "order": {
            "order_id": order.order_id,
            "user_id": order.user_id,
            "restaurant_id": order.restaurant_id,
            "items": json.loads(order.items),
            "total_amount": order.total_amount,
            "status": order.status,
            "created_at": order.created_at
        }
    }


@router.post("/cancel/{user_id}/{order_id}")
def cancel_order(
    user_id: str,
    order_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    order = db.query(OrderDB).filter(
        OrderDB.order_id == order_id,
        OrderDB.user_id == user_id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    if order.status in ["CANCELLED", "DELIVERED"]:
        raise HTTPException(
            status_code=400,
            detail="This order cannot be cancelled"
        )

    order.status = "CANCELLED"
    db.commit()

    return {
        "message": "Order cancelled successfully",
        "order_id": order.order_id,
        "status": order.status
    }


@router.post("/advance/{user_id}/{order_id}")
def advance_order(
    user_id: str,
    order_id: str,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    if current_user["user_id"] != user_id:
        raise HTTPException(status_code=403, detail="Access denied")

    order = db.query(OrderDB).filter(
        OrderDB.order_id == order_id,
        OrderDB.user_id == user_id
    ).first()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    status_flow = [
        "PLACED",
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if order.status in ["CANCELLED", "DELIVERED"]:
        raise HTTPException(
            status_code=400,
            detail="This order cannot be advanced"
        )

    current_status = order.status
    next_status = status_flow[status_flow.index(current_status) + 1]

    order.status = next_status
    db.commit()

    return {
        "message": "Order status updated successfully",
        "order_id": order_id,
        "previous_status": current_status,
        "current_status": next_status
    }
