"""Symptom-based crop health guidance for educational decision support."""


CROPS = ("wheat", "rice", "maize", "tomato", "cotton", "soybean")
SEVERITIES = ("mild", "moderate", "severe")

SYMPTOMS = {
    "yellowing": "Yellowing leaves",
    "spots": "Leaf spots or lesions",
    "orange_pustules": "Orange or rust-colored pustules",
    "white_powder": "White powdery growth",
    "curling": "Curled or distorted leaves",
    "sticky": "Sticky leaves or honeydew",
    "holes": "Holes or chewed leaf edges",
    "frass": "Caterpillar droppings (frass)",
    "wilting": "Wilting despite moist soil",
    "folded_leaves": "Leaves folded or rolled together",
    "dead_heart": "Dead central shoot or white empty heads",
    "mosaic": "Mottled yellow-green leaf pattern",
    "angular_spots": "Angular or water-soaked leaf spots",
    "stunted": "Stunted or uneven growth",
    "root_rot": "Dark, soft, or decaying roots",
}
RULES = (
    {
        "crop": "tomato",
        "symptoms": {"spots"},
        "name": "Early blight (possible fungal disease)",
        "detail": "Leaf spotting can be consistent with early blight, but other leaf problems can look similar.",
    },
    {
        "crop": "tomato",
        "symptoms": {"white_powder"},
        "name": "Powdery mildew (possible fungal disease)",
        "detail": "White powdery growth may be consistent with powdery mildew.",
    },
    {
        "crop": "tomato",
        "symptoms": {"curling", "sticky"},
        "name": "Sap-feeding insects such as aphids or whiteflies",
        "detail": "Curled new growth with sticky honeydew may indicate sap-feeding insects.",
    },
    {
        "crop": "tomato",
        "symptoms": {"holes", "frass"},
        "name": "Fruitworm or other leaf-feeding caterpillars",
        "detail": "Chewed tissue and frass can indicate feeding caterpillars; inspect fruit and leaf undersides.",
    },
    {
        "crop": "tomato",
        "symptoms": {"wilting", "root_rot"},
        "name": "Root stress or possible root disease",
        "detail": "Wilting with damaged roots needs prompt inspection; drainage, heat, and root disease can appear similar.",
    },
    {
        "crop": "wheat",
        "symptoms": {"orange_pustules"},
        "name": "Wheat rust (possible fungal disease)",
        "detail": "Orange or rust-colored pustules may be consistent with a wheat rust; confirm locally.",
    },
    {
        "crop": "wheat",
        "symptoms": {"white_powder"},
        "name": "Powdery mildew (possible fungal disease)",
        "detail": "White powdery patches on leaves or stems may indicate powdery mildew.",
    },
    {
        "crop": "wheat",
        "symptoms": {"spots"},
        "name": "Leaf blotch or other leaf-spot disease",
        "detail": "Leaf lesions have several possible causes; note their shape and spread for an expert.",
    },
    {
        "crop": "wheat",
        "symptoms": {"curling", "sticky"},
        "name": "Aphids or other sap-feeding insects",
        "detail": "Sticky honeydew and curled leaves may indicate sap-feeding insects.",
    },
    {
        "crop": "rice",
        "symptoms": {"spots"},
        "name": "Rice blast or another leaf disease",
        "detail": "Leaf lesions may be consistent with blast or another disease; field diagnosis is needed.",
    },
    {
        "crop": "rice",
        "symptoms": {"folded_leaves", "holes"},
        "name": "Rice leaf folder (possible caterpillar damage)",
        "detail": "Folded leaves with scraped or eaten tissue may indicate leaf-folder larvae.",
    },
    {
        "crop": "rice",
        "symptoms": {"dead_heart", "wilting"},
        "name": "Stem borer (possible)",
        "detail": "Dead central shoots or white empty heads can be consistent with stem-borer damage.",
    },
    {
        "crop": "rice",
        "symptoms": {"yellowing", "stunted"},
        "name": "Nutrient, water, or disease stress",
        "detail": "Yellowing and uneven growth are nonspecific; check water management, roots, and nutrient status.",
    },
    {
        "crop": "maize",
        "symptoms": {"holes", "frass"},
        "name": "Fall armyworm or other caterpillar feeding",
        "detail": "Shot holes and frass in the whorl may indicate caterpillar feeding; inspect plants closely.",
    },
    {
        "crop": "maize",
        "symptoms": {"orange_pustules"},
        "name": "Maize rust (possible fungal disease)",
        "detail": "Rust-colored pustules may indicate maize rust or a similar leaf disease.",
    },
    {
        "crop": "maize",
        "symptoms": {"spots"},
        "name": "Maize leaf blight or another leaf-spot disease",
        "detail": "Leaf lesions can have multiple causes; photograph the pattern and seek local confirmation.",
    },
    {
        "crop": "maize",
        "symptoms": {"mosaic", "stunted"},
        "name": "Possible viral or other systemic stress",
        "detail": "Mottling with stunting may be associated with viral disease, but requires expert confirmation.",
    },
    {
        "crop": "cotton",
        "symptoms": {"holes", "frass"},
        "name": "Bollworm or other caterpillar feeding",
        "detail": "Chewed squares, bolls, or leaves with frass may indicate caterpillar damage.",
    },
    {
        "crop": "cotton",
        "symptoms": {"curling", "sticky"},
        "name": "Aphids or whiteflies (possible)",
        "detail": "Sticky honeydew and curled leaves can be associated with sap-feeding insects.",
    },
    {
        "crop": "cotton",
        "symptoms": {"angular_spots"},
        "name": "Cotton bacterial blight (possible)",
        "detail": "Angular or water-soaked lesions may be consistent with bacterial blight; avoid handling wet plants.",
    },
    {
        "crop": "cotton",
        "symptoms": {"wilting", "root_rot"},
        "name": "Root damage or wilt disease (possible)",
        "detail": "Inspect roots and soil drainage; several stresses can cause wilt symptoms.",
    },
    {
        "crop": "soybean",
        "symptoms": {"mosaic", "curling"},
        "name": "Possible soybean mosaic or other viral disease",
        "detail": "Mottled leaves and distortion may indicate viral disease; confirm with a local crop specialist.",
    },
    {
        "crop": "soybean",
        "symptoms": {"spots"},
        "name": "Frogeye leaf spot or another leaf disease",
        "detail": "Circular or irregular leaf spots have multiple possible causes and need visual confirmation.",
    },
    {
        "crop": "soybean",
        "symptoms": {"white_powder"},
        "name": "Powdery mildew (possible fungal disease)",
        "detail": "White powder-like patches may be consistent with powdery mildew.",
    },
    {
        "crop": "soybean",
        "symptoms": {"holes"},
        "name": "Leaf-feeding beetles or caterpillars",
        "detail": "Chewed leaves may be caused by several insects; inspect plants and estimate affected area.",
    },
)

SYMPTOM_CROPS = {
    symptom_id: sorted({rule["crop"] for rule in RULES if symptom_id in rule["symptoms"]})
    for symptom_id in SYMPTOMS
}

GENERAL_PREVENTION = [
    "Check several plants across the field and inspect both leaf surfaces, stems, and roots before drawing conclusions.",
    "Remove heavily affected plant debris where practical and clean tools between affected and healthy areas.",
    "Keep irrigation water near the soil when appropriate; avoid prolonged leaf wetness and improve drainage.",
    "Record the date, crop stage, symptom spread, and clear photos; seek local agricultural extension advice if symptoms spread.",
]

NON_CHEMICAL_TREATMENTS = {
    "pest": [
        "Hand-remove visible larvae or badly affected leaves when practical; dispose of them away from the crop.",
        "Use physical barriers or insect netting on small plots where suitable, and conserve beneficial insects.",
        "Monitor plants regularly and remove alternate weed hosts around the field where locally appropriate.",
    ],
    "disease": [
        "Remove infected debris where practical and avoid moving soil or plant material from affected areas.",
        "Improve airflow and drainage; water near the soil and avoid unnecessary overhead irrigation.",
        "Use clean planting material and locally recommended crop rotation for the next planting cycle.",
    ],
    "uncertain": [
        "Recheck the same plants in 1–2 days and compare the affected and healthy areas.",
        "Photograph symptoms and ask a local agricultural extension officer or qualified crop adviser to confirm the cause.",
    ],
}


def assess_crop_health(crop_type, selected_symptoms, severity):
    crop = str(crop_type or "").strip().lower()
    symptoms = list(dict.fromkeys(selected_symptoms or []))
    severity_value = str(severity or "").strip().lower()

    if crop not in CROPS:
        raise ValueError("Select a supported crop.")
    if severity_value not in SEVERITIES:
        raise ValueError("Select a symptom severity.")
    unknown = sorted(set(symptoms) - set(SYMPTOMS))
    if unknown:
        raise ValueError("One or more selected symptoms are not recognized.")
    if not symptoms:
        raise ValueError("Select at least one symptom to request an advisory.")

    candidates = []
    for rule in RULES:
        matched = set(symptoms) & rule["symptoms"]
        if rule["crop"] == crop and matched:
            candidates.append(
                {
                    "name": rule["name"],
                    "detail": rule["detail"],
                    "matched_symptoms": [SYMPTOMS[key] for key in symptoms if key in matched],
                    "match_count": len(matched),
                }
            )
    candidates.sort(key=lambda result: result["match_count"], reverse=True)

    if severity_value == "severe" or len(symptoms) >= 4:
        risk = "High"
    elif severity_value == "moderate" or len(symptoms) >= 2:
        risk = "Medium"
    else:
        risk = "Low"

    if candidates:
        possible_identification = candidates[:3]
        treatment_type = (
            "pest"
            if any(
                word in candidate["name"].lower()
                for candidate in possible_identification
                for word in ("insect", "aphid", "whitefly", "worm", "caterpillar", "beetle")
            )
            else "disease"
        )
    else:
        possible_identification = [
            {
                "name": "Cause not identified from the selected symptoms",
                "detail": "These symptoms do not match a crop-specific rule in this demonstration guide.",
                "matched_symptoms": [SYMPTOMS[key] for key in symptoms],
                "match_count": 0,
            }
        ]
        treatment_type = "uncertain"

    pesticide_advisory = (
        "No pesticide is prescribed by this advisory. If a pesticide is being considered, first consult "
        "a qualified local agricultural expert and follow local regulations and the product label. "
        "Confirm the pest or disease, crop approval, protective equipment, re-entry interval, and "
        "pre-harvest interval before any use."
    )
    return {
        "crop_type": crop,
        "symptoms": [{"id": key, "label": SYMPTOMS[key]} for key in symptoms],
        "severity": severity_value.capitalize(),
        "possible_identifications": possible_identification,
        "risk_level": risk,
        "risk_basis": (
            "Risk reflects the reported symptom severity and number of symptoms; it is not a probability "
            "or a confirmed diagnosis."
        ),
        "prevention_suggestions": GENERAL_PREVENTION,
        "non_chemical_treatments": NON_CHEMICAL_TREATMENTS[treatment_type],
        "pesticide_advisory": pesticide_advisory,
        "disclaimer": (
            "Educational, symptom-based possibilities only—not a confirmed diagnosis or a substitute "
            "for local agricultural expertise."
        ),
    }
