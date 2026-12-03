import pytest

from ai_engine.detection.specialized import candidate_category
from app.schemas import IncidentCreate


@pytest.mark.parametrize(
    ("detector", "label", "expected"),
    [
        ("fire_smoke", "fire", "FIRE"),
        ("fire_smoke", "Smoke", "SMOKE"),
        ("weapons", "Gun", "POTENTIAL_WEAPON"),
        ("weapons", "knife", "POTENTIAL_WEAPON"),
        ("weapons", "grenade", "POTENTIAL_WEAPON"),
        ("weapons", "explosion", "EXPLOSION"),
        ("weapons", "unrelated-object", None),
    ],
)
def test_specialized_labels_map_to_review_candidates(detector, label, expected):
    assert candidate_category(detector, label) == expected


@pytest.mark.parametrize("category", ["FIRE", "SMOKE", "POTENTIAL_WEAPON", "EXPLOSION"])
def test_specialized_candidates_are_valid_incident_categories(category):
    incident = IncidentCreate(category=category, description="Candidate requires human review", location="North Hall")
    assert incident.category == category
