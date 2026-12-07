"""
Agent Maths Auditor - Vérifie les calculs dans les tableaux financiers.
Utilise Gemini 3 Pro avec Code Execution pour générer et exécuter du code Python.
"""

import json
import logging
import os
import re
from dataclasses import dataclass
from typing import Optional

from google import genai
from google.genai.types import (
    GenerateContentConfig,
    HttpOptions,
    Tool,
    ToolCodeExecution,
)

from app.core.prompts.maths_auditor_prompt import (
    MATHS_AUDITOR_SYSTEM_PROMPT,
    MATHS_AUDITOR_USER_PROMPT_TEMPLATE,
)
from app.core.utils import GEMINI_API_TIMEOUT, retry_with_backoff

logger = logging.getLogger(__name__)


@dataclass
class MathsAuditResult:
    """Résultat de l'audit mathématique."""

    table_id: str
    executable_code: Optional[str]
    execution_result: Optional[str]
    summary: str
    errors_found: list[dict]
    raw_response: str


class MathsAuditor:
    """
    Agent responsable de la vérification mathématique des tableaux financiers.
    Utilise Gemini avec Code Execution pour générer et exécuter du code Python.
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialise l'agent Maths Auditor.

        Args:
            api_key: Clé API Gemini. Si None, utilise GEMINI_API_KEY depuis .env
        """
        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY non trouvée dans l'environnement")

        self.client = genai.Client(
            api_key=self.api_key,
            http_options=HttpOptions(timeout=GEMINI_API_TIMEOUT * 1000),
        )
        self.model_id = "gemini-2.5-pro"  # Modèle production, meilleur raisonnement pour l'audit financier complexe

        # Configuration du tool Code Execution
        self.code_execution_tool = Tool(code_execution=ToolCodeExecution())

    @staticmethod
    def _parse_value(cell: str) -> float | None:
        """
        Parse une cellule de tableau financier en float.
        Gère : parenthèses négatives, séparateurs de milliers, espaces insécables,
        symboles monétaires, pourcentages.
        """
        if cell is None:
            return None
        s = str(cell).strip()
        if s in ("", "-", "n.a.", "n/a", "N/A", "NA"):
            return None if s in ("n.a.", "n/a", "N/A", "NA") else (0.0 if s == "-" else None)
        if s.startswith("(") and s.endswith(")"):
            s = "-" + s[1:-1]
        s = s.replace("\u202f", "").replace("\xa0", "").replace(" ", "")
        s = s.replace("€", "").replace("k", "").replace("K", "")
        s = s.replace("%", "").replace("pp", "").replace("+", "").strip()
        if "," in s:
            parts = s.split(",")
            if len(parts[-1]) == 3 and parts[-1].isdigit():
                s = s.replace(",", "")
            else:
                s = s.replace(",", ".")
        try:
            return float(s)
        except ValueError:
            return None

    @staticmethod
    def _detect_pct_columns(headers: list[str]) -> list[str]:
        """
        Détecte les colonnes de variation/pourcentage depuis les headers.
        """
        pct_cols = []
        for h in headers:
            h_lower = h.lower()
            if any(
                kw in h_lower for kw in ["var", "%", "evol", "crois", "delta", "pp"]
            ) or re.search(r"\d{2}[-/.]\d{2}", h):
                pct_cols.append(h)
        return pct_cols

    @staticmethod
    def _is_partial_header(cells: list[str]) -> bool:
        """
        Détecte les lignes de headers partiels (multi-niveaux).
        Une ligne est partielle si plus de la moitié de ses cellules sont vides.
        Ex: |   |  |  |  | Juin-22  |   |   |   |   |   |
        """
        if len(cells) <= 1:
            return False
        non_empty = sum(1 for c in cells[1:] if c.strip())
        return non_empty < len(cells[1:]) / 2

    @classmethod
    def _parse_table(cls, table_markdown: str) -> dict:
        """
        Parse un tableau Markdown en dictionnaire Python.
        Gère les headers multi-niveaux en ignorant les lignes partielles.
        Retourne {headers, row_order, data, pct_cols, col_groups}.
        """
        lines = table_markdown.strip().split("\n")
        headers = []
        data = {}
        row_order = []

        for line in lines:
            cells = [c.strip() for c in line.split("|") if c.strip()]
            if not cells:
                continue
            if all(set(c) <= set("- :") for c in cells):
                continue
            if len(cells) <= 1:
                continue
            # P2: ignorer les headers partiels (lignes avec majorité de cellules vides)
            if not headers and cls._is_partial_header(cells):
                continue
            if not headers:
                headers = cells
                continue
            row_name = cells[0]
            row_data = {}
            for i, h in enumerate(headers[1:], 1):
                row_data[h] = cls._parse_value(cells[i]) if i < len(cells) else None
            data[row_name] = row_data
            row_order.append(row_name)

        col_headers = headers[1:] if headers else []
        pct_cols = cls._detect_pct_columns(col_headers)
        col_groups = cls._detect_col_groups(col_headers, data, row_order)

        return {
            "headers": col_headers,
            "row_order": row_order,
            "data": data,
            "pct_cols": pct_cols,
            "col_groups": col_groups,
        }

    @classmethod
    def _detect_col_groups(
        cls,
        headers: list[str],
        data: dict[str, dict],
        row_order: list[str],
    ) -> dict[str, list[str]]:
        """
        Détecte les groupes de colonnes qui se somment dans une colonne total.
        Retourne ex: {"CYT21": ["janv.-21", ...], "Juin-22": ["SpeakEZ", ...]}

        Stratégie : pour chaque colonne candidate (à partir de la 3ème),
        tester si elle est la somme d'un groupe de colonnes consécutives à sa gauche.
        On valide si ça matche sur au moins 3 lignes de données.
        """
        if len(headers) < 3:
            return {}

        col_groups = {}

        # Tester chaque colonne comme potentiel total d'un groupe à sa gauche
        for target_idx in range(2, len(headers)):
            target_col = headers[target_idx]
            # Déjà identifié comme pct → pas un total
            if cls._detect_pct_columns([target_col]):
                continue

            best_group = None
            best_score = 0

            # Tester tous les groupes consécutifs se terminant juste avant target_idx
            for start_idx in range(target_idx - 1):
                group = headers[start_idx:target_idx]
                # Le groupe ne doit pas contenir de colonnes pct
                if cls._detect_pct_columns(group):
                    continue
                # Minimum 2 colonnes dans le groupe
                if len(group) < 2:
                    continue

                matches = 0
                tested = 0
                for row_name in row_order:
                    row = data.get(row_name, {})
                    target_val = row.get(target_col)
                    if target_val is None:
                        continue
                    group_vals = [row.get(h) for h in group]
                    if any(v is None for v in group_vals):
                        continue
                    tested += 1
                    if abs(sum(group_vals) - target_val) <= 1:
                        matches += 1

                # Valider si au moins 3 lignes testées et >80% de match
                if tested >= 3 and matches >= tested * 0.8 and matches > best_score:
                    best_score = matches
                    best_group = group

            if best_group:
                col_groups[target_col] = best_group

        return col_groups

    def audit_table(
        self, table_markdown: str, table_id: str = "table_1", max_retries: int = 4
    ) -> MathsAuditResult:
        """
        Audite un tableau financier en générant et exécutant du code Python.

        Args:
            table_markdown: Le tableau au format Markdown
            table_id: Identifiant du tableau pour le tracking
            max_retries: Nombre de retries en cas de crash sandbox (défaut: 2)

        Returns:
            MathsAuditResult avec le code généré, résultats et erreurs trouvées
        """
        # Parsing côté Python (fiable, déterministe)
        parsed = self._parse_table(table_markdown)

        col_groups_hint = ""
        if parsed["col_groups"]:
            col_groups_hint = (
                f"\n\nGroupes de colonnes detectes (hint — verifie que ca correspond) :\n"
                f"```python\ncol_groups = {repr(parsed['col_groups'])}\n```\n"
                f"Chaque cle est une colonne total, les valeurs sont les colonnes qui la composent. "
                f"Utilise ces groupes pour tes verifications horizontales si ils te semblent corrects."
            )

        user_prompt = (
            MATHS_AUDITOR_USER_PROMPT_TEMPLATE.format(
                headers=parsed["headers"],
                row_order=parsed["row_order"],
                pct_cols=parsed["pct_cols"],
                data_dict=repr(parsed["data"]),
            )
            + col_groups_hint
        )

        # État mutable capturé par la closure pour accumuler les résultats
        state = {
            "executable_code": None,
            "execution_result": None,
            "raw_text": "",
            "errors_found": [],
        }

        def _call_gemini():
            response = self.client.models.generate_content(
                model=self.model_id,
                contents=user_prompt,
                config=GenerateContentConfig(
                    system_instruction=MATHS_AUDITOR_SYSTEM_PROMPT,
                    tools=[self.code_execution_tool],
                    temperature=0.0,
                ),
            )

            executable_code = None
            execution_result = None
            text_parts = []

            if hasattr(response, "candidates") and response.candidates:
                for candidate in response.candidates:
                    if hasattr(candidate, "content") and candidate.content:
                        for part in candidate.content.parts or []:
                            if hasattr(part, "text") and part.text:
                                text_parts.append(part.text)
                            if hasattr(part, "executable_code") and part.executable_code:
                                executable_code = part.executable_code.code
                            if (
                                hasattr(part, "code_execution_result")
                                and part.code_execution_result
                            ):
                                execution_result = part.code_execution_result.output

            state["executable_code"] = executable_code
            state["execution_result"] = execution_result
            state["raw_text"] = "\n".join(text_parts)
            state["errors_found"] = self._parse_errors(execution_result)
            return state

        def _should_retry(result):
            no_execution = result["executable_code"] is None and result["execution_result"] is None
            is_crash = any(e.get("type") == "code_execution_error" for e in result["errors_found"])
            if no_execution:
                logger.warning("Gemini a répondu en texte sans exécuter de code sur %s", table_id)
            elif is_crash:
                logger.warning("Crash sandbox sur %s", table_id)
            return no_execution or is_crash

        retry_with_backoff(
            _call_gemini,
            max_retries=max_retries,
            label=f"maths/{table_id}",
            should_retry=_should_retry,
        )

        summary = self._generate_summary(state["raw_text"], state["errors_found"])

        return MathsAuditResult(
            table_id=table_id,
            executable_code=state["executable_code"],
            execution_result=state["execution_result"],
            summary=summary,
            errors_found=state["errors_found"],
            raw_response=state["raw_text"],
        )

    def _parse_errors(self, execution_result: Optional[str]) -> list[dict]:
        """
        Parse les erreurs depuis le résultat d'exécution du code.

        Tente d'abord le parsing JSON structuré (marqueur __AUDIT_JSON__).
        Si absent ou invalide, fallback sur l'ancien parsing texte.

        Args:
            execution_result: Sortie de l'exécution du code Python

        Returns:
            Liste des erreurs trouvées avec leurs détails
        """
        errors = []
        if not execution_result:
            return errors

        # Détecter les crashs du code généré par Gemini
        if "Traceback" in execution_result:
            logger.error("💥 Crash sandbox Gemini :\n%s", execution_result)
            errors.append(
                {
                    "type": "code_execution_error",
                    "description": "Le code de vérification a crashé pendant l'exécution",
                    "severity": "high",
                }
            )
            return errors

        # Tenter le parsing JSON structuré
        json_errors = self._parse_json_output(execution_result)
        if json_errors is not None:
            return json_errors

        # Fallback : parsing texte (ancien format)
        return self._parse_text_output(execution_result)

    def _parse_json_output(self, execution_result: str) -> Optional[list[dict]]:
        """
        Parse la sortie JSON structurée depuis le marqueur __AUDIT_JSON__.

        Returns:
            Liste d'erreurs si le JSON est trouvé et valide, None sinon (fallback).
        """
        marker = "__AUDIT_JSON__"
        if marker not in execution_result:
            return None

        try:
            json_str = execution_result.split(marker, 1)[1].strip()
            data = json.loads(json_str)
        except (json.JSONDecodeError, IndexError):
            return None

        errors = []

        # Vérifications (seuls les FAIL sont attendus dans la sortie)
        for v in data.get("verifications", []):
            if (
                v.get("statut", "").upper() != "PASS"
            ):  # Skip PASS residuels si le modele en envoie encore
                attendu = v.get("attendu")
                affiche = v.get("affiche")

                # Garde-fou : inversion de signe = faux positif probable
                # Si signes opposés mais valeurs absolues proches (≤2),
                # le modèle a probablement fait une erreur de signe dans son code.
                if (
                    isinstance(attendu, (int, float))
                    and isinstance(affiche, (int, float))
                    and attendu * affiche < 0  # signes opposés
                    and abs(abs(attendu) - abs(affiche)) <= 2  # valeurs absolues proches
                ):
                    continue  # Arrondi + inversion de signe → silencieux

                # Garde-fou : ratio/variation avec écart d'arrondi (≤ 2pp)
                # Gemini ne suit pas toujours le prompt, on filtre côté Python
                ligne_lower = v.get("ligne", "").lower()
                ecart_desc = (v.get("ecart") or "").lower()
                is_pct_check = any(
                    kw in ligne_lower
                    for kw in [
                        "%",
                        "ratio",
                        "variation",
                        "delta",
                        "δ",
                        "evol",
                    ]
                ) or any(kw in ecart_desc for kw in ["point", "pp", "%"])
                if (
                    is_pct_check
                    and isinstance(attendu, (int, float))
                    and isinstance(affiche, (int, float))
                    and abs(abs(attendu) - abs(affiche)) <= 2
                ):
                    continue  # Arrondi acceptable sur ratio/variation → silencieux

                desc = (
                    f"{v.get('ligne', '?')} : attendu {v.get('attendu', '?')}, "
                    f"affiché {v.get('affiche', '?')}"
                )
                if v.get("ecart"):
                    desc += f" — {v['ecart']}"
                errors.append(
                    {
                        "type": "calculation_error",
                        "description": desc,
                        "severity": "high",
                        "affiche": affiche,
                        "ligne": v.get("ligne", ""),
                    }
                )

        # Valeurs INFO : ne garder que les items pertinents
        # Filtrer les "hors perimetre" (lignes %, colonnes variation) — ce sont des logs, pas des anomalies
        for item in data.get("info", []):
            raison = item.get("raison", "")
            raison_lower = raison.lower()
            ligne_lower = item.get("ligne", "").lower()
            if "hors perimetre" in raison_lower or "hors périmètre" in raison_lower:
                continue
            # Filtrer les ratios/variations — arrondis normaux en finance
            is_ratio_or_variation = any(
                kw in raison_lower
                for kw in [
                    "ratio",
                    "variation",
                    "vérification ratio",
                    "verification ratio",
                    "vérification variation",
                    "verification variation",
                ]
            ) or any(
                kw in ligne_lower
                for kw in [
                    "%",
                    "ratio",
                    "variation",
                    "delta",
                    "δ",
                    "evol",
                ]
            )
            if is_ratio_or_variation:
                # Extraire l'écart numérique (formats: "calculé=X vs affiché=Y",
                # "Calculé: X% ... Affiché: Y%", etc.)
                num_match = re.search(
                    r"calcul[ée]*\s*[=:]\s*([-\d.]+)%?\s*(?:vs|\.{3,})\s*affich[ée]*\s*[=:]\s*([-\d.]+)",
                    raison,
                    re.IGNORECASE,
                )
                if num_match:
                    try:
                        ecart = abs(abs(float(num_match.group(1))) - abs(float(num_match.group(2))))
                        if ecart <= 2.0:
                            continue  # Arrondi acceptable → silencieux
                    except ValueError:
                        pass
                else:
                    # Pas d'écart extractible mais c'est un ratio/variation → ignorer
                    # (informatif, vérifié, etc.)
                    continue
            # Ignorer les variations % avec écart numérique extractible <= 2pp
            pct_match = re.search(
                r"([-\d.]+)\s*%\s*(?:vs|\.{3,})\s*([-\d.]+)\s*%",
                raison,
            )
            if pct_match:
                try:
                    ecart = abs(abs(float(pct_match.group(1))) - abs(float(pct_match.group(2))))
                    if ecart <= 2.0:
                        continue
                except ValueError:
                    pass
            errors.append(
                {
                    "type": "manual_review_required",
                    "description": f"{item.get('ligne', '?')} : {item.get('raison', 'à vérifier')}",
                    "severity": "info",
                    "ligne": item.get("ligne", ""),
                }
            )

        return errors

    @staticmethod
    def _parse_text_output(execution_result: str) -> list[dict]:
        """
        Fallback : parse les erreurs depuis le format texte [VERIFICATION]/[INFO].
        Utilisé quand le modèle ne produit pas le marqueur JSON.
        """
        errors = []
        for line in execution_result.split("\n"):
            stripped = line.strip()
            if stripped.upper().startswith("[INFO]"):
                errors.append(
                    {"type": "manual_review_required", "description": stripped, "severity": "info"}
                )
            elif "FAIL" in line.upper():
                errors.append(
                    {"type": "calculation_error", "description": stripped, "severity": "high"}
                )
        return errors

    def _generate_summary(self, response_text: str, errors: list[dict]) -> str:
        """
        Génère un résumé de l'audit.

        Args:
            response_text: Texte de réponse du modèle
            errors: Liste des erreurs trouvées

        Returns:
            Résumé formaté
        """
        hard_errors = [e for e in errors if e["severity"] == "high"]
        manual_reviews = [e for e in errors if e["severity"] == "info"]

        if not hard_errors and not manual_reviews:
            return "✅ Audit terminé - Aucune erreur de calcul détectée"

        parts = []
        if hard_errors:
            parts.append(f"{len(hard_errors)} erreur(s) de calcul détectée(s)")
        if manual_reviews:
            parts.append(f"{len(manual_reviews)} donnée(s) à vérifier manuellement")

        return "⚠️ Audit terminé - " + ", ".join(parts)


def audit_financial_table(table_markdown: str, table_id: str = "table_1") -> MathsAuditResult:
    """
    Fonction helper pour auditer un tableau sans instancier la classe.

    Args:
        table_markdown: Le tableau au format Markdown
        table_id: Identifiant du tableau

    Returns:
        MathsAuditResult
    """
    auditor = MathsAuditor()
    return auditor.audit_table(table_markdown, table_id)
