"""Hand-picked cluster centres of large solar parks and wind belts.

Stopgap for the spike: equal weights, no capacity data. Milestone 2 replaces
this with capacity-weighted plant points pulled from the globe product's
plants API (columns per its data/schema/001_base.sql).
"""
POINTS = {
    "IN-RJ": {
        "solar": [(27.53, 71.92), (27.13, 72.36), (28.02, 73.31), (26.92, 70.90)],   # Bhadla, Phalodi, Bikaner, Jaisalmer
        "wind": [(26.85, 70.60), (25.75, 71.40), (26.50, 71.00)],                    # Jaisalmer, Barmer belts
    },
    "IN-GJ": {
        "solar": [(23.90, 71.20), (23.90, 69.70), (22.25, 72.20)],                   # Charanka, Khavda, Dholera
        "wind": [(23.20, 69.60), (22.20, 69.40), (22.30, 70.80), (21.60, 72.00)],    # Kutch, Dwarka, Rajkot, Bhavnagar
    },
    "IN-TN": {
        "solar": [(9.35, 78.38), (8.80, 78.10), (9.50, 77.90)],                      # Kamuthi, Thoothukudi, Virudhunagar
        "wind": [(8.25, 77.55), (8.90, 77.60), (10.95, 77.30), (10.00, 77.40)],      # Muppandal, Tirunelveli, Palladam, Theni
    },
}


def points_for(state_code: str, tech: str) -> list[tuple[float, float]]:
    return POINTS[state_code][tech]
