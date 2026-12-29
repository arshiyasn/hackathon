"""Domain constants, civic categories, CLIP prompts, and NLP training corpus."""

CIVIC_CATEGORIES = [
    "Garbage & Sanitation",
    "Roads & Potholes",
    "Water Supply",
    "Electricity & Streetlights",
    "Drainage & Sewage",
    "Parks & Public Spaces",
    "Other Civic Issues",
]

CATEGORY_UPLOAD_GUIDELINES = {
    "Garbage & Sanitation": "Capture overflowing bins, accumulated waste piles, or unclean public areas clearly in frame.",
    "Roads & Potholes": "Capture potholes, cracks, cave-ins, or broken pavement with surrounding road context.",
    "Water Supply": "Capture leaking pipes, burst mains, water overflowing, or damaged public connections.",
    "Electricity & Streetlights": "Capture non-working streetlights, broken poles, or exposed/damaged electrical fixtures from a safe distance.",
    "Drainage & Sewage": "Capture blocked drains, overflowing sewage, broken manhole covers, or stagnant drain water.",
    "Parks & Public Spaces": "Capture damaged benches, unsafe playground equipment, broken fencing, or unmaintained public areas.",
    "Other Civic Issues": "Capture a clear, well-lit photograph showing the exact civic problem and immediate surroundings.",
}

CRITICAL_KEYWORDS = {
    "fatal", "live wire", "sparking", "open manhole", "electrocution",
    "collapse", "cave in", "fire", "emergency", "gas leak", "short circuit",
    "sewage flood", "major burst",
}

CATEGORY_ALIASES = {
    "garbage": "Garbage & Sanitation",
    "sanitation": "Garbage & Sanitation",
    "waste": "Garbage & Sanitation",
    "trash": "Garbage & Sanitation",
    "roads": "Roads & Potholes",
    "road": "Roads & Potholes",
    "pothole": "Roads & Potholes",
    "potholes": "Roads & Potholes",
    "water": "Water Supply",
    "water supply": "Water Supply",
    "electricity": "Electricity & Streetlights",
    "streetlight": "Electricity & Streetlights",
    "streetlights": "Electricity & Streetlights",
    "power": "Electricity & Streetlights",
    "drainage": "Drainage & Sewage",
    "sewage": "Drainage & Sewage",
    "drain": "Drainage & Sewage",
    "parks": "Parks & Public Spaces",
    "park": "Parks & Public Spaces",
    "public space": "Parks & Public Spaces",
}

CATEGORY_TO_DEPT_SLUG = {
    "Garbage & Sanitation": "sanitation",
    "Roads & Potholes": "roads-transport",
    "Water Supply": "water-supply",
    "Electricity & Streetlights": "electricity-streetlights",
    "Drainage & Sewage": "drainage-sewage",
    "Parks & Public Spaces": "parks-public-spaces",
}

CLIP_PROMPTS = {
    "Garbage & Sanitation": "a street photo of overflowing garbage waste dump litter on a road",
    "Roads & Potholes": "a photo of a damaged asphalt road with potholes and cracks",
    "Water Supply": "a photo of a leaking water pipe burst main or flooded street water supply",
    "Electricity & Streetlights": "a photo of a broken streetlight electric pole hanging wires or dark road",
    "Drainage & Sewage": "a photo of a blocked open drain overflowing sewage water gutter",
    "Parks & Public Spaces": "a photo of a public park broken bench overgrown garden playground",
}

# Seed corpus for TF-IDF + Logistic Regression NLP classification
TRAINING_CORPUS: list[tuple[str, str]] = [
    # Garbage & Sanitation
    ("overflowing garbage bin rotting waste piled on roadside market", "Garbage & Sanitation"),
    ("trash heap plastic waste foul smell sanitation truck not coming", "Garbage & Sanitation"),
    ("litter dumped near school gate flies mosquitoes street uncleaned", "Garbage & Sanitation"),
    ("dead animal carcass and solid waste abandoned on empty plot", "Garbage & Sanitation"),
    ("municipal dustbin broken garbage spilling onto footpath road", "Garbage & Sanitation"),
    ("daily garbage collection stopped waste overflowing colony corner", "Garbage & Sanitation"),
    ("pile of household trash and debris blocking pedestrian walkway", "Garbage & Sanitation"),
    ("unhygienic open dumping yard near residential apartments foul odor", "Garbage & Sanitation"),
    # Roads & Potholes
    ("deep pothole on main road causing bike accidents traffic jam", "Roads & Potholes"),
    ("damaged asphalt highway cracked tar surface bumpy dangerous drive", "Roads & Potholes"),
    ("road cave in broken pavement near bus stand commuters struggling", "Roads & Potholes"),
    ("missing speed breaker paint and severe potholes after heavy rain", "Roads & Potholes"),
    ("eroded gravel street mud track impassable for auto rickshaw", "Roads & Potholes"),
    ("large crater on junction road tire damage vehicle breakdown", "Roads & Potholes"),
    ("footpath tiles broken slabs missing uneven road repair needed", "Roads & Potholes"),
    ("unfinished road digging left open rubble hazard at intersection", "Roads & Potholes"),
    # Water Supply
    ("drinking water pipeline burst gushing clean water wasted on street", "Water Supply"),
    ("no tap water supply in ward for three days dry overhead tank", "Water Supply"),
    ("muddy contaminated yellow drinking water coming from house tap", "Water Supply"),
    ("leaking water main valve near temple junction low pressure supply", "Water Supply"),
    ("borewell handpump broken public water tanker needed urgently", "Water Supply"),
    ("irregular municipal water timing pressure too weak on upper floor", "Water Supply"),
    ("pipe joint ruptured near market road wasting drinking water", "Water Supply"),
    ("dirty foul smelling tap water health risk children sick", "Water Supply"),
    # Electricity & Streetlights
    ("streetlight not working dark road safety issue at night", "Electricity & Streetlights"),
    ("hanging loose electric wires transformer sparking danger short circuit", "Electricity & Streetlights"),
    ("broken street lamp pole leaning across road power outage", "Electricity & Streetlights"),
    ("flickering LED street lights entire lane completely black after sunset", "Electricity & Streetlights"),
    ("exposed junction box open live electrical cable near bus stop", "Electricity & Streetlights"),
    ("frequent power cut voltage fluctuation damaged appliances feeder fault", "Electricity & Streetlights"),
    ("damaged electric pole bent after storm risky for pedestrians", "Electricity & Streetlights"),
    ("solar streetlight dead battery dark highway crossing accident risk", "Electricity & Streetlights"),
    # Drainage & Sewage
    ("blocked open drain overflowing black sewage water onto road", "Drainage & Sewage"),
    ("stormwater gutter clogged plastic silt flooding houses during rain", "Drainage & Sewage"),
    ("broken manhole cover open sewer pit fatal danger on lane", "Drainage & Sewage"),
    ("sewage leak stinking dirty water stagnant near residential gate", "Drainage & Sewage"),
    ("underground drainage pipe choked wastewater backing up street", "Drainage & Sewage"),
    ("overflowing septic drain breeding mosquitoes dengue risk colony", "Drainage & Sewage"),
    ("collapsed roadside culvert drain slab broken stagnant foul water", "Drainage & Sewage"),
    ("gutter cover missing open drainage trench dangerous at night", "Drainage & Sewage"),
    # Parks & Public Spaces
    ("public park benches broken swings rusted unsafe for children playground", "Parks & Public Spaces"),
    ("overgrown weeds bushes unmaintained garden walking track dirty", "Parks & Public Spaces"),
    ("broken park fence gate stray cattle entering public lawn", "Parks & Public Spaces"),
    ("community ground waterlogged dusty sports track needs repair", "Parks & Public Spaces"),
    ("public toilet filthy broken doors no water near bus stand plaza", "Parks & Public Spaces"),
    ("park fountain defunct dry pond overgrown grass garbage corner", "Parks & Public Spaces"),
    ("damaged children slide seesaw playground equipment hazard park", "Parks & Public Spaces"),
    ("public square seating vandalized lighting dim evening walkers", "Parks & Public Spaces"),
]

URGENT_KEYWORDS = {
    "accident", "fatal", "electric", "sparking", "live wire", "open manhole",
    "manhole", "burst", "flooding", "collapse", "cave in", "fire", "emergency",
    "short circuit", "dangerous", "hazard", "dengue", "contaminated", "raw sewage",
}
HIGH_KEYWORDS = {
    "overflowing", "blocked", "broken", "deep pothole", "no water", "dark road",
    "leak", "leaking", "stagnant", "three days", "hospital", "school", "bus stand",
    "junction", "highway", "main road",
}
LOW_KEYWORDS = {
    "faded", "minor", "small", "trim", "paint", "cosmetic", "bench", "weed",
}


def normalize_category(category: str | None) -> str:
    """Map user-provided category text to a canonical civic category."""
    if not category:
        return "Other"
    cleaned = category.strip()
    if cleaned in CIVIC_CATEGORIES:
        return cleaned
    return CATEGORY_ALIASES.get(cleaned.lower(), cleaned)
