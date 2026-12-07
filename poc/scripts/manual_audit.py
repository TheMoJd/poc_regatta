"""
Test manuel de l'agent Maths Auditor.
Appelle la vraie API Gemini pour valider l'integration end-to-end.

Usage: python -m scripts.manual_audit
"""

import os
import sys
from datetime import datetime

# Ajouter le repertoire racine au path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

from src.agents.maths_auditor import MathsAuditor
from src.core.utils import extract_table_markdown


def save_results(result, input_file: str) -> str:
    """Sauvegarde les resultats d'audit dans un fichier markdown."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"output/audit_results_{timestamp}.md"
    os.makedirs("output", exist_ok=True)

    content = f"""# Rapport d'Audit Mathematique

**Date:** {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}
**Fichier source:** {input_file}
**Table ID:** {result.table_id}

---

## Resume

{result.summary}

---

## Erreurs Detectees ({len(result.errors_found)})

"""
    if result.errors_found:
        for i, error in enumerate(result.errors_found, 1):
            content += f"{i}. {error['description']}\n"
    else:
        content += "Aucune erreur detectee.\n"

    content += f"""
---

## Code Python Genere

```python
{result.executable_code or "Aucun code genere"}
```

---

## Resultat d'Execution

```
{result.execution_result or "Aucun resultat d'execution"}
```

---

## Reponse Complete du Modele

{result.raw_response}
"""

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(content)

    return output_file


def main():
    print("=" * 60)
    print("TEST MANUEL - Agent Maths Auditor")
    print("=" * 60)

    # Charger le fichier extrait
    input_file = "output/Slides de tests_extraction_20260203_150310.md"

    print(f"\n[FILE] Chargement du fichier: {input_file}")

    if not os.path.exists(input_file):
        print(f"[ERROR] Fichier introuvable: {input_file}")
        print("Lancez d'abord l'extraction OCR avec: python -m src.main")
        return

    with open(input_file, "r", encoding="utf-8") as f:
        md_content = f.read()

    # Chercher les tables dans le fichier
    # Les tables extraites par Mistral OCR sont au format:
    #   id='tbl-X.md' content="| ... |" format_='markdown'
    import re

    table_ids = re.findall(r"id='(tbl-\d+\.md)'", md_content)

    if not table_ids:
        print("[ERROR] Aucun tableau trouve dans le fichier d'extraction")
        return

    print(f"\n[INFO] {len(table_ids)} tableau(x) trouve(s): {table_ids}")

    # Extraire le premier tableau
    target_table_id = table_ids[0]
    print(f"\n[TABLE] Extraction du tableau {target_table_id}...")

    # Extraire le bloc brut du tableau pour utiliser extract_table_markdown
    pattern = rf"id='{target_table_id}' content=\"(.+?)\" format_="
    match = re.search(pattern, md_content, re.DOTALL)
    if not match:
        pattern = rf"id='{target_table_id}' content='(.+?)' format_="
        match = re.search(pattern, md_content, re.DOTALL)

    if not match:
        print(f"[ERROR] Impossible d'extraire le tableau {target_table_id}")
        return

    raw_content = match.group(0)  # Le bloc complet pour extract_table_markdown
    table_md = extract_table_markdown(raw_content)

    if not table_md:
        print("[ERROR] Tableau vide apres extraction")
        return

    print("\n--- TABLEAU EXTRAIT ---")
    print(table_md[:500] + "..." if len(table_md) > 500 else table_md)
    print("-" * 40)

    # Initialiser l'agent
    print("\n[AGENT] Initialisation de l'agent Maths Auditor...")
    try:
        auditor = MathsAuditor()
    except ValueError as e:
        print(f"[ERROR] {e}")
        print("Verifiez que GEMINI_API_KEY est definie dans .env")
        return

    # Lancer l'audit
    print("\n[AUDIT] Lancement de l'audit mathematique...")
    print("(Gemini va generer et executer du code Python)\n")

    result = auditor.audit_table(table_md, table_id=target_table_id)

    # Afficher les resultats
    print("\n" + "=" * 60)
    print("RESULTATS DE L'AUDIT")
    print("=" * 60)

    print(f"\n[RESUME] {result.summary}")

    if result.executable_code:
        print("\n--- CODE PYTHON GENERE ---")
        print(result.executable_code)

    if result.execution_result:
        print("\n--- RESULTAT D'EXECUTION ---")
        print(result.execution_result)

    if result.errors_found:
        print(f"\n[WARNING] ERREURS DETECTEES ({len(result.errors_found)}):")
        for i, error in enumerate(result.errors_found, 1):
            print(f"  {i}. {error['description']}")

    print("\n--- REPONSE COMPLETE DU MODELE ---")
    print(result.raw_response)

    # Sauvegarder les resultats
    output_file = save_results(result, input_file)
    print(f"\n[SAVED] Resultats sauvegardes dans: {output_file}")

    print("\n" + "=" * 60)
    print("FIN DU TEST")
    print("=" * 60)


if __name__ == "__main__":
    main()
