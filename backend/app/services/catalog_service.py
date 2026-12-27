
import json
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[3]

DATASET_PATH = (
    PROJECT_ROOT
    / "dataset"
    / "twiggy_genie_v1"
)


def load_json(filename):
    file_path = DATASET_PATH / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


restaurants = load_json("restaurants.json")
dishes = load_json("dishes.json")


restaurant_lookup = {
    restaurant["id"]: restaurant
    for restaurant in restaurants
}


dish_lookup = {
    dish["id"]: dish
    for dish in dishes
}


def get_dataset_summary():
    return {
        "total_restaurants": len(restaurants),
        "total_dishes": len(dishes),
        "restaurant_ids_preserved": "R001" in restaurant_lookup,
        "dish_ids_preserved": "D0001" in dish_lookup
    }
