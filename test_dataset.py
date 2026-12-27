
from backend.app.services.catalog_service import (
    restaurants,
    dishes,
    get_dataset_summary
)

print("DATASET SUMMARY")
print(get_dataset_summary())

print("\nFIRST RESTAURANT")
print(restaurants[0])

print("\nFIRST DISH")
print(dishes[0])
