
import json
from pathlib import Path
from collections import Counter

DATA = Path("dataset/twiggy_genie_v1")

with open(DATA / "dishes.json", encoding="utf-8") as f:
    dishes = json.load(f)

with open(DATA / "restaurants.json", encoding="utf-8") as f:
    restaurants = json.load(f)

restaurant_lookup = {
    r["id"]: r for r in restaurants
}

dessert_words = [
    "rasmalai", "gulab jamun", "brownie",
    "ice cream", "cake", "sweet", "dessert",
    "payasam", "kheer", "halwa", "laddu", "jalebi"
]

desserts = [
    d for d in dishes
    if any(word in d["name"].lower() for word in dessert_words)
]

city_counts = Counter()
city_under_150 = Counter()
city_jain_under_150 = Counter()

for dish in desserts:
    restaurant = restaurant_lookup.get(dish["restaurant_id"])

    if not restaurant:
        continue

    city = restaurant.get("city", "Unknown")

    city_counts[city] += 1

    if dish["price"] <= 150:
        city_under_150[city] += 1

    if (
        dish["price"] <= 150
        and dish.get("veg_type", "").lower() == "veg"
        and dish.get("jain_friendly", False)
    ):
        city_jain_under_150[city] += 1

print("\nDesserts by city:")
for city, count in city_counts.items():
    print(city, ":", count)

print("\nDesserts under Rs.150 by city:")
for city, count in city_under_150.items():
    print(city, ":", count)

print("\nJain-friendly desserts under Rs.150 by city:")
for city, count in city_jain_under_150.items():
    print(city, ":", count)

print("\nDessert restaurant examples:")

shown = set()

for dish in desserts:
    restaurant = restaurant_lookup.get(dish["restaurant_id"])

    if restaurant and restaurant["city"] not in shown:
        shown.add(restaurant["city"])
        print(
            restaurant["city"],
            "|",
            restaurant["name"],
            "|",
            restaurant["cuisine"]
        )
