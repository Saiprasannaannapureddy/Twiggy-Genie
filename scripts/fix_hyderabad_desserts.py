
import json
import shutil
from pathlib import Path
from datetime import datetime

ROOT = Path("dataset/twiggy_genie_v1")

RESTAURANTS_FILE = ROOT / "restaurants.json"
DISHES_FILE = ROOT / "dishes.json"

restaurants = json.loads(
    RESTAURANTS_FILE.read_text(encoding="utf-8")
)

dishes = json.loads(
    DISHES_FILE.read_text(encoding="utf-8")
)

restaurant = next(
    (r for r in restaurants if r["id"] == "R040"),
    None
)

if not restaurant:
    raise ValueError("Restaurant R040 not found")

if restaurant["city"] != "Hyderabad":
    raise ValueError("R040 is not in Hyderabad")

menu = [
    d for d in dishes
    if d["restaurant_id"] == "R040"
]

if len(menu) != 25:
    raise ValueError("Expected exactly 25 dishes for R040")

dessert_ids = {
    "D0996", "D0997", "D0998", "D0999", "D1000"
}

selected = [
    d for d in dishes
    if d["id"] in dessert_ids
]

if len(selected) != 5:
    raise ValueError("Expected five target dish IDs")

if any(d["restaurant_id"] != "R040" for d in selected):
    raise ValueError("A target dish belongs to another restaurant")

backup_time = datetime.now().strftime("%Y%m%d_%H%M%S")

shutil.copy2(
    RESTAURANTS_FILE,
    ROOT / f"restaurants.json.backup_{backup_time}"
)

shutil.copy2(
    DISHES_FILE,
    ROOT / f"dishes.json.backup_{backup_time}"
)

restaurant["cuisine"] = "Seafood, Desserts"
restaurant["description"] = (
    "Seafood dishes and dairy-free fruit desserts "
    "in Hyderabad, prepared fresh."
)

dessert_data = [
    {
        "name": "Fresh Fruit Bowl",
        "price": 99,
        "prep_minutes": 5,
        "rating": 4.5
    },
    {
        "name": "Mango Sorbet",
        "price": 120,
        "prep_minutes": 10,
        "rating": 4.4
    },
    {
        "name": "Watermelon Sorbet",
        "price": 110,
        "prep_minutes": 10,
        "rating": 4.3
    },
    {
        "name": "Date and Raisin Bites",
        "price": 90,
        "prep_minutes": 8,
        "rating": 4.2
    },
    {
        "name": "Banana Date Bites",
        "price": 80,
        "prep_minutes": 8,
        "rating": 4.4
    }
]

for dish_id, dessert in zip(sorted(dessert_ids), dessert_data):
    dish = next(d for d in dishes if d["id"] == dish_id)

    dish.update({
        "name": dessert["name"],
        "veg_type": "veg",
        "jain_friendly": True,
        "spice_level": 0,
        "allergens": [],
        "price": dessert["price"],
        "prep_minutes": dessert["prep_minutes"],
        "rating": dessert["rating"]
    })

all_ids = [d["id"] for d in dishes]

if len(all_ids) != 3000 or len(set(all_ids)) != 3000:
    raise ValueError("Dish count or unique IDs validation failed")

if len([d for d in dishes if d["restaurant_id"] == "R040"]) != 25:
    raise ValueError("R040 menu count validation failed")

RESTAURANTS_FILE.write_text(
    json.dumps(restaurants, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

DISHES_FILE.write_text(
    json.dumps(dishes, indent=2, ensure_ascii=False),
    encoding="utf-8"
)

print("Hyderabad dessert update completed.")
print("Restaurant:", restaurant["name"])
print("Cuisine:", restaurant["cuisine"])
print("Total dishes:", len(dishes))
print("R040 menu count:", 25)
print("New desserts:")

for dish in dishes:
    if dish["id"] in dessert_ids:
        print(
            dish["id"],
            "|",
            dish["name"],
            "| Rs.",
            dish["price"],
            "| Jain:",
            dish["jain_friendly"]
        )

print("Backups created successfully.")
