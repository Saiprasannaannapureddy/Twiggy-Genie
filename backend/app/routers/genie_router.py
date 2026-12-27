
import re
import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.models.db_models import (
    GenieConversationDB,
    UserDB,
    CartDB,
    OrderDB
)
from backend.app.routers.auth_router import get_current_user
from backend.app.routers.cart_router import add_dish_to_user_cart
from backend.app.routers.order_router import preview_order, place_order
from backend.app.services.catalog_service import (
    dishes,
    restaurants,
    dish_lookup,
    restaurant_lookup
)
from backend.app.services.gemini_service import understand_message

router = APIRouter(prefix="/genie", tags=["Genie AI Agent"])


class GenieRequest(BaseModel):
    message: str


class GenieSelectionRequest(BaseModel):
    dish_id: str
    quantity: int = 1


class GenieConfirmationRequest(BaseModel):
    confirmation_id: str
    confirm_high_budget: bool = False


def normalize_allergen(value):
    aliases = {
        "peanuts": "peanut",
        "tree_nuts": "tree_nut",
        "dairy": "milk",
        "shrimp": "shellfish",
        "prawns": "shellfish",
        "soya": "soy"
    }

    value = str(value).lower().strip().replace("-", "_").replace(" ", "_")
    return aliases.get(value, value)


def get_user_preferences(user):
    allergens = user.get("allergens") or []

    if isinstance(allergens, str):
        try:
            allergens = json.loads(allergens)
        except json.JSONDecodeError:
            allergens = []

    return {
        "diet": user["diet"].lower(),
        "allergens": [
            normalize_allergen(item)
            for item in allergens
        ],
        "budget": float(user["default_budget"])
    }


def merge_request_allergens(preferences, ai_intent, previous_context):
    allergens = set(preferences["allergens"])

    previous_allergens = previous_context.get("request_allergens", [])

    if isinstance(previous_allergens, list):
        allergens.update(
            normalize_allergen(item)
            for item in previous_allergens
        )

    requested_allergens = ai_intent.get("allergens", [])

    if isinstance(requested_allergens, list):
        allergens.update(
            normalize_allergen(item)
            for item in requested_allergens
        )

    preferences["allergens"] = sorted(allergens)

    return preferences


def get_profile_city(user):
    address = (user.get("address") or "").lower()

    for restaurant in restaurants:
        city = restaurant["city"]

        if city.lower() in address:
            return city

    return None


def extract_budget(message):
    match = re.search(
        r"(?:under|below|within|budget of|less than|max(?:imum)?|upto|up to)\s*(?:₹|rs\.?|rupees?)?\s*(\d+)",
        message.lower()
    )

    if match:
        return float(match.group(1))

    return None


def extract_city(message):
    available_cities = {
        restaurant["city"].lower(): restaurant["city"]
        for restaurant in restaurants
    }

    text = message.lower()

    for city in available_cities:
        if city in text:
            return available_cities[city]

    return None


def extract_dish_keyword(message):
    keywords = [
        "paneer", "biryani", "dosa", "idli", "pizza",
        "burger", "pasta", "noodles", "fried rice",
        "sandwich", "chicken", "mutton", "fish",
        "prawn", "samosa", "vada", "khichdi",
        "salad", "upma", "rasmalai", "dessert"
    ]

    text = str(message).lower()

    for keyword in keywords:
        if keyword in text:
            return keyword

    return None


def is_dessert_request(message):
    text = str(message or "").lower()
    return bool(re.search(r"\b(dessert|desserts|sweet|sweets)\b", text))


def is_dessert_name(name):
    text = str(name or "").lower()

    dessert_terms = [
        "dessert", "cake", "ice cream", "gulab", "jamun",
        "fruit", "custard", "rasmalai", "brownie",
        "kheer", "halwa", "ladoo", "laddu",
        "payasam", "kulfi", "sweet"
    ]

    return any(term in text for term in dessert_terms)


def is_followup(message):
    phrases = [
        "cheaper", "less expensive", "lower price",
        "less spicy", "milder", "not spicy",
        "more spicy", "spicier", "show more",
        "more options", "other options",
        "another option", "make it cheaper",
        "make it less spicy"
    ]

    return any(phrase in message.lower() for phrase in phrases)


def extract_ordinal(message):
    text = message.lower()

    patterns = {
        "first": 0,
        "1st": 0,
        "second": 1,
        "2nd": 1,
        "third": 2,
        "3rd": 2,
        "fourth": 3,
        "4th": 3,
        "fifth": 4,
        "5th": 4
    }

    for word, index in patterns.items():
        if re.search(r"\b" + word + r"\b", text):
            return index

    return None


def is_recommendation_selection(message, ai_intent):
    if ai_intent.get("item_reference"):
        return True

    return extract_ordinal(message) is not None


def extract_quantity(message):
    text = message.lower()

    quantities = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5,
        "six": 6,
        "seven": 7,
        "eight": 8,
        "nine": 9,
        "ten": 10
    }

    quantity_pattern = (
        r"(one|two|three|four|five|six|seven|eight|nine|ten|\d+)"
    )

    patterns = [
        r"\b(?:add|order|put|include|remove|delete|take out)\s+"
        + quantity_pattern + r"\b",

        r"\bfor\s+" + quantity_pattern + r"\b",

        r"\bquantity\s*(?:of)?\s*" + quantity_pattern + r"\b",

        r"\bqty\s*(?:of)?\s*" + quantity_pattern + r"\b",

        r"\b" + quantity_pattern +
        r"\s*(?:x|plates?|items?|pieces?|servings?|portions?|combos?)\b"
    ]

    for pattern in patterns:
        match = re.search(pattern, text)

        if match:
            value = match.group(1)

            if value.isdigit():
                return int(value)

            return quantities.get(value)

    return None


def detect_local_intent(message, context):
    text = message.lower().strip()

    if (
        re.search(r"\b(clear|empty|remove all|delete all)\b", text)
        and re.search(r"\b(cart|basket)\b", text)
    ):
        return "clear_cart"

    if (
        re.search(r"\b(show|view|display|check)\b.*\bcart\b", text)
        or re.search(r"\bwhat(?:'s| is)\s+in\s+my\s+cart\b", text)
        or text in ["cart", "my cart"]
    ):
        return "view_cart"

    if (
        re.search(r"\b(remove|delete|take out)\b", text)
        and re.search(r"\b(cart|basket)\b", text)
    ):
        return "remove_from_cart"

    if (
        re.search(r"\b(add|put|include)\b", text)
        and re.search(r"\b(cart|basket)\b", text)
    ):
        return "add_to_cart"

    if (
        re.search(r"\b(track|check status|where is)\b", text)
        and "order" in text
    ):
        return "track_order"

    if (
        re.search(r"\b(cancel|stop)\b", text)
        and "order" in text
    ):
        return "cancel_order"

    ordinal = extract_ordinal(text)

    if ordinal is not None and context.get("recommendations"):
        return "add_to_cart"

    if any(phrase in text for phrase in [
        "checkout",
        "ready to order",
        "proceed to order",
        "place my order"
    ]):
        return "preview_order"

    if text in ["yes", "yes please", "confirm", "confirm order"]:
        if context.get("pending_confirmation_id"):
            return "confirm_order"

    return None


def get_conversation_context(db, user_id):
    conversation = db.query(GenieConversationDB).filter(
        GenieConversationDB.user_id == user_id
    ).first()

    if not conversation:
        return {}

    try:
        return json.loads(conversation.conversation_data or "{}")
    except (json.JSONDecodeError, TypeError):
        return {}


def save_conversation_context(db, user_id, context):
    conversation = db.query(GenieConversationDB).filter(
        GenieConversationDB.user_id == user_id
    ).first()

    if not conversation:
        conversation = GenieConversationDB(
            user_id=user_id,
            conversation_data=json.dumps(context),
            updated_at=datetime.now(timezone.utc).isoformat()
        )
        db.add(conversation)
    else:
        conversation.conversation_data = json.dumps(context)
        conversation.updated_at = datetime.now(timezone.utc).isoformat()

    db.commit()


def clear_pending_confirmation(context):
    context.pop("pending_confirmation_id", None)
    context.pop("pending_requires_budget_confirmation", None)


def is_expired_confirmation_error(error):
    detail = str(error.detail).lower()

    return (
        error.status_code in [400, 404]
        and (
            "expir" in detail
            or "confirmation" in detail
            or "invalid" in detail
        )
    )


def get_dish_keywords(ai_dish, message):
    if not ai_dish:
        keyword = extract_dish_keyword(message)
        return [keyword] if keyword else []

    text = str(ai_dish).lower()

    ignored_words = {
        "food", "dish", "meal", "something", "please",
        "spicy", "mild", "indian", "style", "type",
        "jain", "vegetarian", "veg", "nonveg",
        "under", "below", "rupees", "hyderabad",
        "bengaluru", "mumbai", "delhi", "chennai",
        "pune", "restaurant", "restaurants",
        "large", "small", "medium", "regular",
        "combo", "plate", "portion", "with", "and"
    }

    words = re.findall(r"[a-z]+", text)

    matched_words = [
        word for word in words
        if word not in ignored_words
        and len(word) >= 3
        and any(word in dish["name"].lower() for dish in dishes)
    ]

    if matched_words:
        return matched_words

    keyword = extract_dish_keyword(message)

    return [keyword] if keyword else []


def find_matching_dishes(
    preferences,
    city,
    budget,
    dish_keywords,
    spice_mode,
    cuisine=None,
    ai_jain_friendly=False,
    max_spice_level=None,
    dessert_only=False
):
    results = []

    for dish in dishes:
        restaurant = restaurant_lookup.get(dish["restaurant_id"])

        if not restaurant:
            continue

        if restaurant.get("is_open") is False:
            continue

        if city and restaurant["city"].lower() != city.lower():
            continue

        if cuisine and cuisine.lower() not in restaurant["cuisine"].lower():
            continue

        if dish["price"] > budget:
            continue

        if dessert_only and not is_dessert_name(dish["name"]):
            continue

        veg_type = dish["veg_type"].lower()

        if preferences["diet"] == "veg" and veg_type != "veg":
            continue

        if preferences["diet"] == "jain" or ai_jain_friendly:
            if veg_type != "veg" or not dish.get("jain_friendly", False):
                continue

        dish_allergens = {
            normalize_allergen(item)
            for item in dish.get("allergens", [])
        }

        if dish_allergens.intersection(preferences["allergens"]):
            continue

        if spice_mode == "spicy" and dish["spice_level"] < 3:
            continue

        if spice_mode == "mild" and dish["spice_level"] > 1:
            continue

        if max_spice_level is not None:
            if dish["spice_level"] > max_spice_level:
                continue

        if dish_keywords:
            dish_name = dish["name"].lower()

            if not all(
                keyword in dish_name
                for keyword in dish_keywords
            ):
                continue

        results.append(dish)

    return sorted(
        results,
        key=lambda item: item["rating"],
        reverse=True
    )[:5]


def get_cart_details(db, user_id):
    cart_items = db.query(CartDB).filter(
        CartDB.user_id == user_id
    ).all()

    items = []
    total = 0

    for item in cart_items:
        dish = dish_lookup.get(item.dish_id)

        if not dish:
            continue

        restaurant = restaurant_lookup.get(dish["restaurant_id"])
        item_total = dish["price"] * item.quantity
        total += item_total

        items.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant_id": dish["restaurant_id"],
            "restaurant_name": restaurant["name"] if restaurant else None,
            "price": dish["price"],
            "quantity": item.quantity,
            "item_total": item_total
        })

    return {
        "user_id": user_id,
        "items": items,
        "total_amount": total
    }


def resolve_dish(ai_intent, context, city=None, cart_items=None):
    dish_id = ai_intent.get("dish_id")

    if dish_id and dish_id in dish_lookup:
        return dish_lookup[dish_id]

    reference = ai_intent.get("item_reference")

    if reference:
        reference = str(reference).lower().strip()

        reference_indexes = {
            "first": 0,
            "1": 0,
            "first dish": 0,
            "first one": 0,
            "second": 1,
            "2": 1,
            "second dish": 1,
            "second one": 1,
            "third": 2,
            "3": 2,
            "third dish": 2,
            "third one": 2,
            "fourth": 3,
            "4": 3,
            "fourth dish": 3,
            "fourth one": 3,
            "fifth": 4,
            "5": 4,
            "fifth dish": 4,
            "fifth one": 4
        }

        index = reference_indexes.get(reference)
        recommendations = context.get("recommendations", [])

        if index is not None and index < len(recommendations):
            return dish_lookup.get(
                recommendations[index].get("dish_id")
            )

    dish_name = ai_intent.get("dish_name")

    if not dish_name:
        return None

    name = str(dish_name).lower().strip()

    source = dishes

    if cart_items is not None:
        cart_ids = {item.dish_id for item in cart_items}
        source = [
            dish for dish in dishes
            if dish["id"] in cart_ids
        ]

    candidates = [
        dish for dish in source
        if dish["name"].lower() == name
    ]

    if not candidates:
        candidates = [
            dish for dish in source
            if name in dish["name"].lower()
        ]

    if city and cart_items is None:
        candidates = [
            dish for dish in candidates
            if restaurant_lookup.get(dish["restaurant_id"], {}).get(
                "city", ""
            ).lower() == city.lower()
        ]

    if len(candidates) == 1:
        return candidates[0]

    return None


def resolve_dish_candidates(
    ai_intent,
    preferences,
    city,
    budget=None,
    message=None
):
    dish_name = ai_intent.get("dish_name") or message

    if not dish_name:
        return []

    dessert_only = is_dessert_request(message or dish_name)

    keywords = (
        []
        if dessert_only
        else get_dish_keywords(dish_name, message or dish_name)
    )

    if not keywords and not dessert_only:
        return []

    selected_budget = budget if budget is not None else preferences["budget"]

    return find_matching_dishes(
        preferences=preferences,
        city=city,
        budget=selected_budget,
        dish_keywords=keywords,
        spice_mode=None,
        cuisine=ai_intent.get("cuisine"),
        ai_jain_friendly=preferences["diet"] == "jain",
        max_spice_level=None,
        dessert_only=dessert_only
    )


def check_same_restaurant(db, user_id, restaurant_id):
    existing_cart = db.query(CartDB).filter(
        CartDB.user_id == user_id
    ).all()

    existing_restaurant_ids = {
        dish_lookup[item.dish_id]["restaurant_id"]
        for item in existing_cart
        if item.dish_id in dish_lookup
    }

    if len(existing_restaurant_ids) > 1:
        raise HTTPException(
            status_code=400,
            detail="Your cart contains dishes from multiple restaurants. Please clear your cart first."
        )

    if existing_restaurant_ids and restaurant_id not in existing_restaurant_ids:
        raise HTTPException(
            status_code=400,
            detail="Please order from the same restaurant or clear your cart first."
        )


def add_dish_to_cart_action(dish, quantity, user, db):
    if quantity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be greater than zero"
        )

    restaurant = restaurant_lookup.get(dish["restaurant_id"])

    if not restaurant:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    if restaurant.get("is_open") is False:
        raise HTTPException(
            status_code=400,
            detail="This restaurant is currently closed"
        )

    user_id = user["user_id"]

    check_same_restaurant(
        db,
        user_id,
        restaurant["id"]
    )

    user_db = db.query(UserDB).filter(
        UserDB.user_id == user_id
    ).first()

    if not user_db:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    add_dish_to_user_cart(
        user_db,
        dish["id"],
        quantity,
        db
    )

    return get_cart_details(db, user_id)


def find_cart_dish_by_name(db, user_id, dish_name):
    cart_items = db.query(CartDB).filter(
        CartDB.user_id == user_id
    ).all()

    name = str(dish_name or "").lower().strip()

    if not name:
        if len(cart_items) == 1:
            return cart_items[0], cart_items

        return None, cart_items

    matches = [
        item for item in cart_items
        if item.dish_id in dish_lookup
        and name in dish_lookup[item.dish_id]["name"].lower()
    ]

    if len(matches) == 1:
        return matches[0], cart_items

    exact_matches = [
        item for item in matches
        if dish_lookup[item.dish_id]["name"].lower() == name
    ]

    if len(exact_matches) == 1:
        return exact_matches[0], cart_items

    return None, cart_items


def is_explicit_high_budget_confirmation(message):
    text = message.lower()

    phrases = [
        "confirm high budget",
        "confirm the high budget",
        "i agree to the high budget",
        "i accept the amount above 2000",
        "i agree to pay above 2000",
        "yes, confirm above 2000",
        "yes confirm the amount"
    ]

    return any(phrase in text for phrase in phrases)


def get_requested_order_id(
    ai_intent,
    message,
    previous_context,
    db,
    user_id
):
    order_id = ai_intent.get("order_id")

    if order_id:
        order = db.query(OrderDB).filter(
            OrderDB.order_id == str(order_id),
            OrderDB.user_id == user_id
        ).first()

        if order:
            return order.order_id

    text = message.lower()

    explicit_id_match = re.search(
        r"\border\s*(?:id|number|#)\s*[:#-]?\s*([a-zA-Z0-9-]+)",
        text
    )

    if explicit_id_match:
        requested_id = explicit_id_match.group(1)

        order = db.query(OrderDB).filter(
            OrderDB.order_id == requested_id,
            OrderDB.user_id == user_id
        ).first()

        if order:
            return order.order_id

    if any(word in text for word in ["last", "latest", "recent", "previous"]):
        last_order_id = previous_context.get("last_order_id")

        if last_order_id:
            order = db.query(OrderDB).filter(
                OrderDB.order_id == last_order_id,
                OrderDB.user_id == user_id
            ).first()

            if order:
                return order.order_id

        order = db.query(OrderDB).filter(
            OrderDB.user_id == user_id
        ).order_by(
            OrderDB.created_at.desc()
        ).first()

        if order:
            return order.order_id

    return None


@router.post("/chat")
def genie_chat(
    request: GenieRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    message = request.message.strip()

    if not message:
        return {
            "status": "clarification_required",
            "message": "What would you like to eat today?"
        }

    text = message.lower()
    user_id = user["user_id"]

    preferences = get_user_preferences(user)
    previous_context = get_conversation_context(db, user_id)

    try:
        ai_intent = understand_message(
            message,
            previous_context
        )
    except Exception:
        ai_intent = {}

    if not isinstance(ai_intent, dict):
        ai_intent = {}

    preferences = merge_request_allergens(
        preferences,
        ai_intent,
        previous_context
    )

    local_intent = detect_local_intent(
        message,
        previous_context
    )

    if local_intent:
        ai_intent["intent"] = local_intent

    ordinal_index = extract_ordinal(message)

    if ordinal_index is not None and previous_context.get("recommendations"):
        ai_intent["item_reference"] = [
            "first",
            "second",
            "third",
            "fourth",
            "fifth"
        ][ordinal_index]

    intent = ai_intent.get("intent", "search_food")

    explicit_order_request = bool(
        re.search(
            r"\b(order|buy)\b|\bfor\s+(?:two|2|\d+)\b",
            text
        )
        and (
            ai_intent.get("dish_name")
            or ai_intent.get("dish_id")
            or extract_dish_keyword(message)
        )
        and local_intent not in [
            "track_order",
            "cancel_order",
            "view_cart",
            "clear_cart",
            "remove_from_cart"
        ]
    )

    if explicit_order_request:
        intent = "add_to_cart"

    if (
        ai_intent.get("clarification_needed")
        and not local_intent
        and not explicit_order_request
    ):
        return {
            "status": "clarification_required",
            "message": ai_intent.get("clarification_question")
            or "Could you clarify what you would like?"
        }

    if intent == "view_cart":
        cart = get_cart_details(db, user_id)

        return {
            "status": "cart_found",
            "message": "Here is your current cart.",
            "cart": cart
        }

    if intent == "clear_cart":
        db.query(CartDB).filter(
            CartDB.user_id == user_id
        ).delete(synchronize_session=False)

        db.commit()

        previous_context.pop("pending_quantity", None)
        previous_context.pop("pending_explicit_order", None)
        previous_context.pop("recommendations", None)
        clear_pending_confirmation(previous_context)

        save_conversation_context(
            db,
            user_id,
            previous_context
        )

        return {
            "status": "cart_cleared",
            "message": "Your cart has been cleared successfully.",
            "cart": get_cart_details(db, user_id)
        }

    if intent == "add_to_cart":
        city = (
            previous_context.get("city")
            or get_profile_city(user)
        )

        selection_followup = is_recommendation_selection(
            message,
            ai_intent
        )

        dish = resolve_dish(
            ai_intent,
            previous_context,
            city
        )

        if not dish:
            requested_budget = extract_budget(message)

            candidates = resolve_dish_candidates(
                ai_intent,
                preferences,
                city,
                requested_budget,
                message
            )

            if not candidates:
                return {
                    "status": "clarification_required",
                    "message": (
                        "I couldn't find a suitable matching dish in your city "
                        "within your saved budget and food preferences. "
                        "No order has been placed. Would you like to choose an "
                        "available alternative? I will wait for your confirmation "
                        "before adding or placing anything. If an available "
                        "alternative's total is above ₹2000, I'll ask you to "
                        "confirm that amount first."
                    ),
                    "requires_confirmation": bool(explicit_order_request)
                }

            if len(candidates) > 1:
                recommendations = []

                for candidate in candidates:
                    restaurant = restaurant_lookup.get(
                        candidate["restaurant_id"]
                    )

                    if not restaurant:
                        continue

                    recommendations.append({
                        "dish_id": candidate["id"],
                        "dish_name": candidate["name"],
                        "restaurant_id": restaurant["id"],
                        "restaurant_name": restaurant["name"],
                        "restaurant_city": restaurant["city"],
                        "price": candidate["price"],
                        "rating": candidate["rating"],
                        "jain_friendly": candidate["jain_friendly"],
                        "spice_level": candidate["spice_level"]
                    })

                previous_context["city"] = city
                previous_context["recommendations"] = recommendations
                previous_context["pending_explicit_order"] = (
                    explicit_order_request
                    or previous_context.get("pending_explicit_order", False)
                )

                extracted_quantity = extract_quantity(message)

                if extracted_quantity is not None:
                    previous_context["pending_quantity"] = extracted_quantity
                else:
                    previous_context["pending_quantity"] = ai_intent.get(
                        "quantity", 1
                    )

                save_conversation_context(
                    db,
                    user_id,
                    previous_context
                )

                return {
                    "status": "multiple_matches",
                    "message": (
                        "I found multiple suitable dishes. Please choose one "
                        "by saying first, second, third or by providing its "
                        "dish ID. No order has been placed. I will wait for "
                        "your confirmation before placing the order."
                    ),
                    "quantity_requested": previous_context["pending_quantity"],
                    "recommendations": recommendations,
                    "requires_confirmation": bool(
                        previous_context.get("pending_explicit_order", False)
                    )
                }

            dish = candidates[0]

        if (
            selection_followup
            and previous_context.get("pending_quantity") is not None
        ):
            quantity = previous_context["pending_quantity"]
        else:
            extracted_quantity = extract_quantity(message)

            quantity = (
                extracted_quantity
                if extracted_quantity is not None
                else ai_intent.get("quantity", 1)
            )

        if not isinstance(quantity, int) or isinstance(quantity, bool):
            quantity = 1

        if quantity <= 0:
            raise HTTPException(
                status_code=400,
                detail="Quantity must be greater than zero"
            )

        should_preview_order = (
            explicit_order_request
            or previous_context.get("pending_explicit_order", False)
        )

        cart = add_dish_to_cart_action(
            dish,
            quantity,
            user,
            db
        )

        previous_context["city"] = city
        previous_context.pop("pending_quantity", None)
        previous_context.pop("recommendations", None)
        previous_context.pop("pending_explicit_order", None)

        if should_preview_order:
            order_preview = preview_order(
                user_id,
                current_user=user,
                db=db
            )

            previous_context["pending_confirmation_id"] = (
                order_preview.get("confirmation_id")
            )

            previous_context["pending_requires_budget_confirmation"] = (
                order_preview.get("requires_budget_confirmation", False)
            )

            save_conversation_context(
                db,
                user_id,
                previous_context
            )

            return {
                "status": "order_preview",
                "message": "Your requested items have been added. Please review your order. It has not been placed.",
                "cart": cart,
                "order_preview": order_preview,
                "order_placed": False
            }

        save_conversation_context(
            db,
            user_id,
            previous_context
        )

        return {
            "status": "item_added",
            "message": f"{quantity} x {dish['name']} added to your cart.",
            "cart": cart,
            "order_placed": False,
            "next_step": "You can view your cart or ask for an order preview."
        }

    if intent == "remove_from_cart":
        cart_items = db.query(CartDB).filter(
            CartDB.user_id == user_id
        ).all()

        dish_id = ai_intent.get("dish_id")
        cart_item = None

        if dish_id:
            cart_item = next(
                (item for item in cart_items if item.dish_id == dish_id),
                None
            )
        else:
            cart_item, cart_items = find_cart_dish_by_name(
                db,
                user_id,
                ai_intent.get("dish_name")
            )

        if not cart_item:
            return {
                "status": "clarification_required",
                "message": "Which item in your cart would you like to remove?"
            }

        remove_quantity = (
            ai_intent.get("remove_quantity")
            or extract_quantity(message)
        )

        if not isinstance(remove_quantity, int) or isinstance(remove_quantity, bool):
            remove_quantity = cart_item.quantity

        if remove_quantity <= 0:
            return {
                "status": "clarification_required",
                "message": "Please specify a valid quantity to remove."
            }

        if remove_quantity >= cart_item.quantity:
            db.delete(cart_item)
        else:
            cart_item.quantity -= remove_quantity

        db.commit()

        return {
            "status": "item_removed",
            "message": "Your cart has been updated.",
            "cart": get_cart_details(db, user_id)
        }

    if intent == "preview_order":
        result = preview_order(
            user_id,
            current_user=user,
            db=db
        )

        previous_context["pending_confirmation_id"] = result.get(
            "confirmation_id"
        )
        previous_context["pending_requires_budget_confirmation"] = result.get(
            "requires_budget_confirmation", False
        )

        save_conversation_context(
            db,
            user_id,
            previous_context
        )

        return {
            "status": "order_preview",
            "message": "Please review your order. Your order has not been placed.",
            "order_preview": result,
            "order_placed": False
        }

    if intent == "confirm_order":
        confirmation_id = previous_context.get(
            "pending_confirmation_id"
        )

        if not confirmation_id:
            return {
                "status": "confirmation_required",
                "message": "There is no pending order preview. Please ask me to preview your order first."
            }

        requires_budget_confirmation = previous_context.get(
            "pending_requires_budget_confirmation",
            False
        )

        confirm_high_budget = False

        if requires_budget_confirmation:
            if not is_explicit_high_budget_confirmation(text):
                return {
                    "status": "budget_confirmation_required",
                    "message": "Your order exceeds ₹2,000. Please explicitly confirm that you agree to this amount before I place the order.",
                    "order_placed": False
                }

            confirm_high_budget = True

        try:
            result = place_order(
                user_id=user_id,
                confirmation_id=confirmation_id,
                confirm_high_budget=confirm_high_budget,
                current_user=user,
                db=db
            )

        except HTTPException as error:
            if is_expired_confirmation_error(error):
                clear_pending_confirmation(previous_context)

                save_conversation_context(
                    db,
                    user_id,
                    previous_context
                )

                return {
                    "status": "confirmation_expired",
                    "message": "Your order preview has expired. Please request a new order preview before confirming.",
                    "order_placed": False
                }

            raise

        previous_context["last_order_id"] = result.get("order_id")
        clear_pending_confirmation(previous_context)

        save_conversation_context(
            db,
            user_id,
            previous_context
        )

        return {
            "status": "order_placed",
            "message": "Your order has been placed successfully.",
            "order": result
        }

    if intent == "track_order":
        order_id = get_requested_order_id(
            ai_intent,
            message,
            previous_context,
            db,
            user_id
        )

        if not order_id:
            return {
                "status": "tracking_required",
                "message": "Please provide your order ID or ask me to track your last order."
            }

        order = db.query(OrderDB).filter(
            OrderDB.order_id == order_id,
            OrderDB.user_id == user_id
        ).first()

        if not order:
            return {
                "status": "order_not_found",
                "message": "I couldn't find that order. Please check your order ID."
            }

        previous_context["last_order_id"] = order.order_id

        save_conversation_context(
            db,
            user_id,
            previous_context
        )

        return {
            "status": "order_tracked",
            "message": "Here is your latest order status.",
            "order": {
                "order_id": order.order_id,
                "restaurant_id": order.restaurant_id,
                "total_amount": order.total_amount,
                "status": order.status,
                "created_at": order.created_at
            }
        }

    if intent == "cancel_order":
        order_id = get_requested_order_id(
            ai_intent,
            message,
            previous_context,
            db,
            user_id
        )

        if not order_id:
            return {
                "status": "cancellation_required",
                "message": "Please provide your order ID or ask me to cancel your last order."
            }

        order = db.query(OrderDB).filter(
            OrderDB.order_id == order_id,
            OrderDB.user_id == user_id
        ).first()

        if not order:
            return {
                "status": "order_not_found",
                "message": "I couldn't find that order. Please check your order ID."
            }

        if order.status in ["CANCELLED", "DELIVERED"]:
            return {
                "status": "cancellation_not_allowed",
                "message": f"This order cannot be cancelled because its status is {order.status}."
            }

        order.status = "CANCELLED"
        db.commit()
        db.refresh(order)

        previous_context["last_order_id"] = order.order_id

        save_conversation_context(
            db,
            user_id,
            previous_context
        )

        return {
            "status": "order_cancelled",
            "message": "Your order has been cancelled successfully.",
            "order_id": order.order_id,
            "order_status": order.status
        }

    if intent == "general_question":
        return {
            "status": "general_question",
            "message": "I can help you find food, manage your cart, preview orders and track your orders. What would you like to do?"
        }

    followup = is_followup(text) and bool(previous_context)

    ai_city = ai_intent.get("city")

    available_cities = {
        restaurant["city"].lower(): restaurant["city"]
        for restaurant in restaurants
    }

    if isinstance(ai_city, str):
        ai_city = available_cities.get(ai_city.lower())
    else:
        ai_city = None

    city = (
        ai_city
        or extract_city(message)
        or previous_context.get("city")
        or get_profile_city(user)
    )

    ai_budget = ai_intent.get("max_budget")

    if isinstance(ai_budget, (int, float)) and not isinstance(ai_budget, bool):
        budget = float(ai_budget)
    else:
        budget = extract_budget(message)

    if budget is None:
        budget = previous_context.get(
            "budget",
            preferences["budget"]
        )

    if followup and any(
        item in text
        for item in ["cheaper", "less expensive", "lower price"]
    ):
        budget = min(
            budget,
            previous_context.get("budget", budget) * 0.8
        )

    ai_dish = ai_intent.get("dish_name")

    dessert_only = is_dessert_request(message)

    dish_keywords = (
        []
        if dessert_only
        else get_dish_keywords(ai_dish, message)
    )

    if not dish_keywords and followup and not dessert_only:
        previous_keywords = previous_context.get("dish_keywords", [])

        if isinstance(previous_keywords, str):
            previous_keywords = [previous_keywords]

        dish_keywords = previous_keywords

    spice_mode = (
        previous_context.get("spice_mode")
        if followup else None
    )

    ai_spice = ai_intent.get("max_spice_level")

    if isinstance(ai_spice, (int, float)) and not isinstance(ai_spice, bool):
        if ai_spice <= 1:
            spice_mode = "mild"
        elif ai_spice >= 3:
            spice_mode = "spicy"
        else:
            spice_mode = None
    elif any(
        item in text
        for item in ["less spicy", "milder", "not spicy", "mild"]
    ):
        spice_mode = "mild"
    elif any(
        item in text
        for item in ["more spicy", "spicier", "very spicy"]
    ):
        spice_mode = "spicy"

    vague_requests = [
        "something nice",
        "anything",
        "surprise me",
        "whatever",
        "something good"
    ]

    if any(item in text for item in vague_requests) and not followup:
        return {
            "status": "clarification_required",
            "message": "What type of food would you prefer, and what is your budget?"
        }

    if (
        ("prawn" in text or "shrimp" in text)
        and "shellfish" in preferences["allergens"]
    ):
        return {
            "status": "safety_restriction",
            "message": "I cannot recommend prawns because shellfish is listed as an allergy."
        }

    if (
        "chinese" in text
        and any(
            item in preferences["allergens"]
            for item in ["soy", "soya"]
        )
    ):
        return {
            "status": "safety_restriction",
            "message": "I cannot safely recommend a Chinese dish without verifying its soy content. Would you like another cuisine?"
        }

    ai_diet = str(ai_intent.get("diet") or "").lower()

    ai_jain_friendly = (
        ai_intent.get("jain_friendly") is True
        or "jain" in text
        or ai_diet == "jain"
        or previous_context.get("jain_friendly", False)
        or preferences["diet"] == "jain"
    )

    cuisine = ai_intent.get("cuisine") or (
        previous_context.get("cuisine") if followup else None
    )

    max_spice_level = ai_intent.get("max_spice_level")

    if not isinstance(max_spice_level, int) or isinstance(max_spice_level, bool):
        max_spice_level = None

    matches = find_matching_dishes(
        preferences,
        city,
        budget,
        dish_keywords,
        spice_mode,
        cuisine,
        ai_jain_friendly,
        max_spice_level,
        dessert_only=dessert_only
    )

    recommendations = []

    for dish in matches:
        restaurant = restaurant_lookup.get(dish["restaurant_id"])

        if not restaurant:
            continue

        recommendations.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant_id": restaurant["id"],
            "restaurant_name": restaurant["name"],
            "restaurant_city": restaurant["city"],
            "price": dish["price"],
            "rating": dish["rating"],
            "jain_friendly": dish["jain_friendly"],
            "spice_level": dish["spice_level"]
        })

    context = {
        **previous_context,
        "last_message": message,
        "city": city,
        "budget": budget,
        "dish_keywords": dish_keywords,
        "spice_mode": spice_mode,
        "cuisine": cuisine,
        "jain_friendly": ai_jain_friendly,
        "recommendations": recommendations,
        "request_allergens": preferences["allergens"]
    }

    save_conversation_context(
        db,
        user_id,
        context
    )

    if not recommendations:
        return {
            "status": "no_safe_matches",
            "message": "I couldn't find an available restaurant or dish matching your location, budget and saved food preferences. Would you like to try another option?",
            "city_used": city,
            "budget_used": budget,
            "ai_understanding": {
                "intent": intent,
                "diet": ai_intent.get("diet"),
                "jain_friendly": ai_jain_friendly,
                "dish_name": ai_intent.get("dish_name"),
                "cuisine": cuisine
            }
        }

    return {
        "status": "recommendations_found",
        "message": "Here are available dishes matching your request and saved food preferences.",
        "preferences_used": {
            **preferences,
            "budget": budget
        },
        "city_used": city,
        "conversation_memory": {
            "followup_detected": followup,
            "context_saved": True
        },
        "ai_understanding": {
            "intent": intent,
            "diet": ai_intent.get("diet"),
            "dish_name": ai_intent.get("dish_name"),
            "cuisine": cuisine,
            "jain_friendly": ai_jain_friendly
        },
        "recommendations": recommendations,
        "next_step": "Choose a dish by name or number. I will add it to your cart and show you the updated cart."
    }


@router.post("/select")
def genie_select_dish(
    request: GenieSelectionRequest,
    user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user_id = user["user_id"]

    if request.quantity <= 0:
        raise HTTPException(
            status_code=400,
            detail="Quantity must be greater than zero"
        )

    if request.dish_id not in dish_lookup:
        raise HTTPException(
            status_code=404,
            detail="Dish not found"
        )

    dish = dish_lookup[request.dish_id]

    cart = add_dish_to_cart_action(
        dish,
        request.quantity,
        user,
        db
    )

    order_preview = preview_order(
        user_id,
        current_user=user,
        db=db
    )

    context = get_conversation_context(db, user_id)

    context["pending_confirmation_id"] = order_preview.get(
        "confirmation_id"
    )
    context["pending_requires_budget_confirmation"] = (
        order_preview.get("requires_budget_confirmation", False)
    )

    save_conversation_context(
        db,
        user_id,
        context
    )

    return {
        "message": "Dish added successfully. Please review your order.",
        "cart": cart,
        "order_preview": order_preview,
        "order_placed": False,
        "next_step": "Review the order preview. A separate confirmation is required before placing the order."
    }


@router.post("/confirm")
def confirm_genie_order(
    request: GenieConfirmationRequest,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db)
):
    user_id = current_user["user_id"]

    try:
        result = place_order(
            user_id=user_id,
            confirmation_id=request.confirmation_id,
            confirm_high_budget=request.confirm_high_budget,
            current_user=current_user,
            db=db
        )

    except HTTPException as error:
        if is_expired_confirmation_error(error):
            context = get_conversation_context(db, user_id)

            clear_pending_confirmation(context)

            save_conversation_context(
                db,
                user_id,
                context
            )

            return {
                "status": "confirmation_expired",
                "message": "Your order preview has expired. Please request a new order preview before confirming.",
                "order_placed": False
            }

        raise

    context = get_conversation_context(db, user_id)

    context["last_order_id"] = result.get("order_id")
    clear_pending_confirmation(context)

    save_conversation_context(
        db,
        user_id,
        context
    )

    return {
        "message": "Order placed successfully",
        "order": result
    }
