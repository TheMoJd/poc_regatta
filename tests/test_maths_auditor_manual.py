"""
Test manuel de l'agent Maths Auditor.
Utilise le fichier extrait par Mistral OCR pour tester Gemini Code Execution.

Usage: python -m tests.test_maths_auditor_manual
"""

import os
import sys
import re
import io
from datetime import datetime

# Forcer UTF-8 pour Windows
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

# Ajouter le répertoire racine au path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv
load_dotenv()

from src.agents.maths_auditor import MathsAuditor


def extract_table_from_markdown(md_content: str, table_id: str) -> str:
    """
    Extrait un tableau du fichier markdown extrait par Mistral OCR.

    Args:
        md_content: Contenu du fichier markdown
        table_id: ID du tableau (ex: 'tbl-0.md')

    Returns:
        Contenu du tableau au format markdown
    """
    # Pattern pour extraire le contenu du tableau (jusqu'a "' format_=")
    pattern = rf"id='{table_id}' content=\"(.+?)\" format_="
    match = re.search(pattern, md_content, re.DOTALL)

    if not match:
        # Essayer avec des apostrophes simples
        pattern = rf"id='{table_id}' content='(.+?)' format_="
        match = re.search(pattern, md_content, re.DOTALL)

    if match:
        # Remplacer les \n echappes par de vrais retours a la ligne
        return match.group(1).replace('\\n', '\n')

    return ""


def save_results(result, input_file: str) -> str:
    """
    Sauvegarde les resultats d'audit dans un fichier markdown.

    Args:
        result: MathsAuditResult
        input_file: Nom du fichier source

    Returns:
        Chemin du fichier cree
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = f"output/audit_results_{timestamp}.md"

    # S'assurer que le dossier output existe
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

    content += """
---

## Code Python Genere

```python
"""
    content += result.executable_code or "Aucun code genere"
    content += """
```

---

## Resultat d'Execution

```
"""
    content += result.execution_result or "Aucun resultat d'execution"
    content += """
```

---

## Reponse Complete du Modele

"""
    content += result.raw_response

    with open(output_file, "w", encoding="utf-8") as f:
        f.write(content)

    return output_file


def main():
    print("=" * 60)
    print("TEST MANUEL - Agent Maths Auditor")
    print("=" * 60)

    # Charger le fichier extrait
    input_file = "input/Pitch xref X Polar.ia 20.11-11_extraction.md"

    print(f"\n[FILE] Chargement du fichier: {input_file}")

    with open(input_file, "r", encoding="utf-8") as f:
        md_content = f.read()

    # Extraire le tableau P&L (tbl-0)
    print("\n[TABLE] Extraction du tableau P&L (tbl-0)...")
    table_pl = extract_table_from_markdown(md_content, "tbl-0.md")

    if not table_pl:
        print("[ERROR] Impossible d'extraire le tableau tbl-0")
        return

    print("\n--- TABLEAU EXTRAIT ---")
    print(table_pl[:500] + "..." if len(table_pl) > 500 else table_pl)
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

    result = auditor.audit_table(table_pl, table_id="P&L_Arctica")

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
