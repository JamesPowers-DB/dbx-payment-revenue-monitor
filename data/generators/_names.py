"""Lightweight name generator. Replaces Faker for a sandbox-friendly install."""

from __future__ import annotations

import numpy as np


# Surnames / place names used as roots for business names.
_SURNAMES = (
    "Abbott", "Avery", "Bailey", "Barrett", "Beckett", "Blair", "Brennan", "Brooks",
    "Callahan", "Carver", "Chandler", "Chapman", "Cole", "Corbett", "Davenport",
    "Davis", "Donovan", "Ellis", "Emerson", "Farrell", "Fielding", "Flynn",
    "Garrett", "Graham", "Griffin", "Hale", "Harper", "Hastings", "Hayes",
    "Holloway", "Huxley", "Ingram", "Jennings", "Kendrick", "Larson", "Lindgren",
    "Maddox", "Mercer", "Morgan", "Nolan", "Oakley", "Paxton", "Quimby",
    "Redding", "Rivers", "Sheridan", "Stockton", "Thatcher", "Underhill", "Vance",
    "Walker", "Whitaker", "Yates", "Zimmerman",
)

_PLACES = (
    "North Park", "Oak Ridge", "Linden", "Riverside", "Elmwood", "Harbor",
    "Willow Creek", "Stonebridge", "Maple", "Copper Hill", "Laurel", "Cedar",
    "Silver Lake", "Pinehurst", "Brookside", "Fairview", "Meadow", "Hollow",
    "Ashford", "Birchwood", "Crestview", "Hilltop", "Lakeshore", "Midtown",
)

# Segment-aware word banks. Keeps names on-theme so the generated data reads right.
_SEGMENT_WORDS: dict[str, tuple[str, ...]] = {
    "restaurants": (
        "Kitchen", "Bistro", "Grill", "Tavern", "Cafe", "Eatery", "Table",
        "Hearth", "Noodle Bar", "BBQ", "Pizzeria", "Diner", "Chophouse",
    ),
    "retail_apparel": (
        "Outfitters", "Threads", "Apparel Co", "Closet", "Style House",
        "Boutique", "Wardrobe", "Fashion", "Denim Bar", "Tailors",
    ),
    "entertainment": (
        "Cinema", "Playhouse", "Arcade", "Lounge", "Music Hall", "Escape Room",
        "Events", "Bowling", "Gaming", "Skate Park",
    ),
    "grocery": (
        "Market", "Grocers", "Foods", "Pantry", "Fresh Mart", "Provisions",
        "Corner Store", "Market Hall", "Farm Stand",
    ),
    "fuel": (
        "Fuel", "Gas & Go", "Station", "Service Station", "Truck Stop",
        "Energy", "Filling Station", "Petroleum",
    ),
    "healthcare": (
        "Clinic", "Medical", "Health Partners", "Family Practice",
        "Urgent Care", "Dental", "Vision Center", "Pharmacy", "Wellness",
    ),
    "utilities": (
        "Utilities", "Telecom", "Energy Co", "Power & Light", "Communications",
        "Broadband", "Services", "Water District",
    ),
}

_SUFFIXES = ("LLC", "Inc", "Group", "Co", "Partners", "Holdings")

# Small pool of cities/states — realistic enough without being Faker-scale.
_CITY_STATES = (
    ("Atlanta", "GA"), ("Austin", "TX"), ("Boise", "ID"), ("Boston", "MA"),
    ("Charlotte", "NC"), ("Chicago", "IL"), ("Columbus", "OH"), ("Dallas", "TX"),
    ("Denver", "CO"), ("Des Moines", "IA"), ("Durham", "NC"), ("Fresno", "CA"),
    ("Houston", "TX"), ("Indianapolis", "IN"), ("Kansas City", "MO"),
    ("Knoxville", "TN"), ("Las Vegas", "NV"), ("Louisville", "KY"),
    ("Madison", "WI"), ("Memphis", "TN"), ("Miami", "FL"), ("Minneapolis", "MN"),
    ("Nashville", "TN"), ("Oklahoma City", "OK"), ("Omaha", "NE"),
    ("Orlando", "FL"), ("Philadelphia", "PA"), ("Phoenix", "AZ"),
    ("Pittsburgh", "PA"), ("Portland", "OR"), ("Raleigh", "NC"),
    ("Richmond", "VA"), ("Sacramento", "CA"), ("Salt Lake City", "UT"),
    ("San Antonio", "TX"), ("San Diego", "CA"), ("Seattle", "WA"),
    ("St. Louis", "MO"), ("Tampa", "FL"), ("Tucson", "AZ"), ("Tulsa", "OK"),
)


class NameFactory:
    """Produces on-theme business and location names from a seeded Generator."""

    def __init__(self, rng: np.random.Generator):
        self._rng = rng

    def company(self, segment_name: str) -> str:
        rng = self._rng
        words = _SEGMENT_WORDS.get(segment_name, ("Co", "Group"))
        word = str(rng.choice(words))
        pattern = int(rng.integers(0, 4))
        if pattern == 0:
            root = str(rng.choice(_SURNAMES))
            name = f"{root} {word}"
        elif pattern == 1:
            root = str(rng.choice(_PLACES))
            name = f"{root} {word}"
        elif pattern == 2:
            root = str(rng.choice(_SURNAMES))
            suffix = str(rng.choice(_SUFFIXES))
            name = f"{root} {word} {suffix}"
        else:
            a = str(rng.choice(_SURNAMES))
            b = str(rng.choice(_SURNAMES))
            name = f"{a} & {b} {word}"
        return name

    def city_state(self) -> tuple[str, str]:
        idx = int(self._rng.integers(0, len(_CITY_STATES)))
        city, state = _CITY_STATES[idx]
        return city, state
