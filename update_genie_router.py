from pathlib import Path
import re
import shutil

path = Path("backend/app/routers/genie_router.py")

if not path.exists():
    raise SystemExit("ERROR: genie_router.py not found.")

source = path.read_text(encoding="utf-8")

backup = path.with_name("genie_router_before_dessert_update.py")
shutil.copy2(path, backup)

def replace_once(old, new, label):
    global source
    count = source.count(old)
    if count != 1:
        raise SystemExit(
            f"STOP: Expected exactly one occurrence for {label}; found {count}. "
            f"Original file is unchanged. Backup: {backup}"
        )
    source = source.replace(old, new, 1)

# 1. Correct budget extraction, including rupee and Rs. formats.
pattern = r"def extract_budget\(message\):.*?\n\n\ndef extract_city"

replacement = '''def extract_budget(message):
    match = re.search(
        r"(?:under|below|within|budget of|less than|max(?:imum)?|upto|up to)\\\\s*(?:|rs\\\\.?|rupees?)?\\\\s*(\\\\d+)",
        message.lower()
    )

    if match:
        return float(match.group(1))

    return None


def extract_city'''

source, count = re.subn(
    pattern,
    replacement,
    source,
    count=1,
    flags=re.S
)

if count != 1:
    raise SystemExit("STOP: Could not safely update extract_budget().")

# 2. Add dessert-category helpers.
helper = '''def is_dessert_request(message):
    text = str(message or "").lower()
    return bool(re.search(r"\\\\b(dessert|desserts|sweet|sweets)\\\\b", text))


def is_dessert_name(name):
    text = str(name or "").lower()

    dessert_terms = [
        "dessert", "cake", "ice cream", "gulab", "jamun",
        "fruit", "custard", "rasmalai", "brownie",
        "kheer", "halwa", "ladoo", "laddu",
        "payasam", "kulfi", "sweet"
    ]

    return any(term in text for term in dessert_terms)


'''

replace_once(
    "def is_followup(message):",
    helper + "def is_followup(message):",
    "dessert helper insertion"
)

# 3. Add dessert_only to the matching function.
replace_once(
    '''    ai_jain_friendly=False,
    max_spice_level=None
):''',
    '''    ai_jain_friendly=False,
    max_spice_level=None,
    dessert_only=False
):''',
    "find_matching_dishes signature"
)

# 4. Filter dessert names before collecting and ranking results.
replace_once(
    '''        if dish["price"] > budget:
            continue

        veg_type = dish["veg_type"].lower()''',
    '''        if dish["price"] > budget:
            continue

        if dessert_only and not is_dessert_name(dish["name"]):
            continue

        veg_type = dish["veg_type"].lower()''',
    "dessert filtering"
)

# 5. Update add-to-cart candidate search.
replace_once(
    '''    keywords = get_dish_keywords(
        dish_name,
        message or dish_name
    )

    if not keywords:
        return []

    selected_budget = budget if budget is not None else preferences["budget"]

    return find_matching_dishes(''',
    '''    dessert_only = is_dessert_request(message or dish_name)

    keywords = (
        []
        if dessert_only
        else get_dish_keywords(dish_name, message or dish_name)
    )

    if not keywords and not dessert_only:
        return []

    selected_budget = budget if budget is not None else preferences["budget"]

    return find_matching_dishes(''',
    "add-to-cart candidate keywords"
)

replace_once(
    '''        ai_jain_friendly=preferences["diet"] == "jain",
        max_spice_level=None
    )''',
    '''        ai_jain_friendly=preferences["diet"] == "jain",
        max_spice_level=None,
        dessert_only=dessert_only
    )''',
    "add-to-cart candidate filtering"
)

# 6. Update normal recommendation search.
replace_once(
    '''    ai_dish = ai_intent.get("dish_name")

    dish_keywords = get_dish_keywords(
        ai_dish,
        message
    )

    if not dish_keywords and followup:''',
    '''    ai_dish = ai_intent.get("dish_name")

    dessert_only = is_dessert_request(message)

    dish_keywords = (
        []
        if dessert_only
        else get_dish_keywords(ai_dish, message)
    )

    if not dish_keywords and followup and not dessert_only:''',
    "normal recommendation keywords"
)

replace_once(
    '''        ai_jain_friendly,
        max_spice_level
    )''',
    '''        ai_jain_friendly,
        max_spice_level,
        dessert_only=dessert_only
    )''',
    "normal recommendation filtering"
)

# 7. Correct the high-budget confirmation message.
source = source.replace(
    "Your order exceeds â‚¹2,000.",
    "Your order exceeds Rs. 2,000."
)

path.write_text(source, encoding="utf-8")

print("SUCCESS: genie_router.py updated.")
print("Backup:", backup)
