"""
Manifest des erreurs attendues pour chaque fixture de test.

Chaque entree mappe un nom de fixture a :
- error_count : nombre minimum d'erreurs attendues
- has_errors : boolean
- expected_summary_contains : sous-chaine attendue dans le summary
- error_descriptions_contain : sous-chaines attendues dans les descriptions d'erreurs
"""

EXPECTED = {
    "pl_correct": {
        "error_count": 0,
        "has_errors": False,
        "expected_summary_contains": "Aucune erreur",
    },
    "pl_sum_error": {
        "error_count": 1,
        "has_errors": True,
        "expected_summary_contains": "erreur(s)",
        "error_descriptions_contain": ["FAIL"],
    },
    "pl_percentage_error": {
        "error_count": 1,
        "has_errors": True,
        "expected_summary_contains": "erreur(s)",
        "error_descriptions_contain": ["FAIL"],
    },
    "pl_multiple_errors": {
        "error_count": 2,
        "has_errors": True,
        "expected_summary_contains": "erreur(s)",
        "error_descriptions_contain": ["FAIL"],
    },
}
