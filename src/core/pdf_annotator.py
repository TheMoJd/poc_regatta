"""
PDF Annotator — Surligne les anomalies detectees directement dans le PDF original.

Utilise PyMuPDF (fitz) pour :
- Localiser les valeurs erronees via recherche textuelle + variantes financieres
- Appliquer des annotations de surlignage colorees par categorie
- Fallback : bordure coloree autour des images (tableaux en capture d'ecran)
- Ajouter un bandeau de statut par page

Strategies d'annotation (par ordre de priorite) :
1. Surlignage textuel precis — quand le texte est vectoriel dans le PDF
2. Bordure sur images — quand le tableau est une capture d'ecran (PPTX exporte)

Couleurs (par severite, sauf cross-ref qui garde sa couleur categorie) :
- Rouge   : erreur confirmee (CRITICAL, HIGH)
- Orange  : a verifier manuellement / non verifiable (LOW_CONFIDENCE)
- Violet  : incoherences inter-pages (CROSS_REF)
"""

import logging
import re
from typing import Dict, List, Tuple

import fitz

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────
# Palette de couleurs (RGB 0-1)
# ──────────────────────────────────────────────

SEVERITY_COLORS: Dict[str, Tuple[float, float, float]] = {
    "CRITICAL":       (0.94, 0.20, 0.20),  # Rouge — erreur confirmee
    "HIGH":           (0.94, 0.20, 0.20),  # Rouge — erreur confirmee
    "LOW_CONFIDENCE": (1.00, 0.55, 0.00),  # Orange — a verifier / non verifiable
}

CROSS_REF_COLOR: Tuple[float, float, float] = (0.56, 0.18, 0.89)  # Violet
DEFAULT_COLOR: Tuple[float, float, float] = (0.50, 0.50, 0.50)    # Gris

BANNER_COLORS: Dict[str, Tuple[float, float, float]] = {
    "CLEAN":      (0.30, 0.69, 0.31),
    "FLAGGED":    (0.95, 0.55, 0.07),
    "UNREADABLE": (0.83, 0.18, 0.18),
}

HIGHLIGHT_OPACITY = 0.35
MAX_HIGHLIGHTS_PER_TERM = 5

# Fallback : bordure autour des images (tableaux en capture d'ecran)
BORDER_WIDTH = 2.5
BORDER_OPACITY = 0.85
MIN_IMAGE_AREA_RATIO = 0.02  # Ignore les images < 2% de la page (logos, icones)


class PDFAnnotator:
    """
    Genere une copie annotee du PDF original avec les anomalies surlignees.

    Chaque anomalie est localisee via ses `search_terms` (valeurs a chercher
    dans le PDF) et surlignee avec une couleur dependant de sa categorie.
    Un bandeau de statut (CLEAN / FLAGGED / UNREADABLE) est ajoute en haut
    a droite de chaque page.

    Les annotations sont des highlights PDF natifs : le lecteur PDF affiche
    un popup avec la description de l'anomalie au survol.
    """

    def annotate(self, pdf_bytes: bytes, report) -> bytes:
        """
        Point d'entree principal. Retourne le PDF annote en bytes.

        Args:
            pdf_bytes: Bytes bruts du PDF original.
            report: AuditReport complet (depuis l'orchestrateur).

        Returns:
            PDF annote en bytes. Retourne l'original inchange en cas d'erreur.
        """
        try:
            return self._annotate_internal(pdf_bytes, report)
        except Exception as e:
            logger.error("Annotation PDF echouee: %s", e, exc_info=True)
            return pdf_bytes

    # ── Pipeline interne ──────────────────────────

    def _annotate_internal(self, pdf_bytes: bytes, report) -> bytes:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        page_index = self._build_page_index(report)

        for page_idx in range(len(doc)):
            page = doc[page_idx]
            page_num = page_idx + 1
            anomalies = page_index.get(page_num, [])

            page_result = next(
                (p for p in report.pages if p.page_number == page_num),
                None,
            )
            status = page_result.status if page_result else "CLEAN"

            for anomaly in anomalies:
                self._highlight_anomaly(page, anomaly)

            self._add_page_banner(page, status, len(anomalies))

        result_bytes = doc.tobytes(deflate=True)
        doc.close()
        return result_bytes

    # ── Index par page ────────────────────────────

    @staticmethod
    def _build_page_index(report) -> Dict[int, list]:
        """Regroupe toutes les anomalies par numero de page."""
        index: Dict[int, list] = {}

        for page_result in report.pages:
            for anomaly in page_result.anomalies:
                pn = anomaly.page_number or page_result.page_number
                if pn > 0:
                    index.setdefault(pn, []).append(anomaly)

        for anomaly in report.cross_slide_anomalies:
            for m in re.finditer(r'page(\d+)', anomaly.context):
                pn = int(m.group(1))
                index.setdefault(pn, []).append(anomaly)

        return index

    # ── Couleur par severite ─────────────────────

    @staticmethod
    def _color_for(anomaly) -> Tuple[float, float, float]:
        """Choisit la couleur selon la severite (rouge/orange) ou la categorie (violet)."""
        if anomaly.category == "CROSS_REF":
            return CROSS_REF_COLOR
        return SEVERITY_COLORS.get(anomaly.severity, DEFAULT_COLOR)

    # ── Surlignage ────────────────────────────────

    def _highlight_anomaly(self, page: fitz.Page, anomaly) -> int:
        """
        Surligne les search_terms d'une anomalie sur la page.

        Strategie en 2 temps :
        1. Recherche textuelle precise (texte vectoriel dans le PDF)
        2. Fallback : bordure coloree autour des images de la page
           (pour les tableaux colles en capture d'ecran)

        Retourne le nombre d'annotations posees.
        """
        color = self._color_for(anomaly)
        total = 0

        # Strategie 1 : surlignage textuel precis
        for term in (anomaly.search_terms or []):
            rects = self._search_term(page, term)
            for rect in rects[:MAX_HIGHLIGHTS_PER_TERM]:
                annot = page.add_highlight_annot(rect)
                annot.set_colors(stroke=color)
                annot.set_opacity(HIGHLIGHT_OPACITY)
                annot.set_info(
                    title=anomaly.category,
                    content=anomaly.description,
                )
                annot.update()
                total += 1

        # Strategie 2 : fallback bordure sur images
        if total == 0:
            total = self._fallback_border_highlight(page, anomaly, color)

        return total

    # ── Fallback : bordure sur images ────────────

    def _fallback_border_highlight(
        self,
        page: fitz.Page,
        anomaly,
        color: Tuple[float, float, float],
    ) -> int:
        """
        Dessine une bordure coloree autour des images significatives de la page.

        Utilise quand la recherche textuelle echoue (le tableau est une image,
        pas du texte vectoriel). Ajoute une etiquette de categorie et une note
        PDF cliquable avec la description complete de l'anomalie.
        """
        try:
            images = page.get_images(full=True)
        except Exception:
            return 0

        if not images:
            return 0

        page_area = page.rect.width * page.rect.height
        if page_area == 0:
            return 0

        total = 0
        for img in images:
            xref = img[0]
            try:
                rects = page.get_image_rects(xref)
            except Exception:
                continue

            for rect in rects:
                if rect.is_empty or rect.is_infinite:
                    continue
                if (rect.width * rect.height) / page_area < MIN_IMAGE_AREA_RATIO:
                    continue

                self._draw_image_border(page, rect, anomaly, color)
                total += 1

        return total

    def _draw_image_border(
        self,
        page: fitz.Page,
        rect: fitz.Rect,
        anomaly,
        color: Tuple[float, float, float],
    ):
        """
        Dessine une bordure coloree + note PDF cliquable autour d'une image.

        Resultat visuel :
        ┌───────────────────────────┐
        │                           │  📌 (note cliquable)
        │   [image du tableau]      │
        │                           │
        └───────────────────────────┘
        """
        # Bordure elargie autour de l'image
        border = fitz.Rect(rect)
        border.x0 -= 1
        border.y0 -= 1
        border.x1 += 1
        border.y1 += 1

        shape = page.new_shape()
        shape.draw_rect(border)
        shape.finish(
            color=color, fill=None,
            width=BORDER_WIDTH, stroke_opacity=BORDER_OPACITY,
        )
        shape.commit(overlay=True)

        # Note PDF (icone cliquable → popup avec description)
        note_x = min(border.x1 + 4, page.rect.width - 20)
        note_y = max(border.y0 + 2, 4)
        annot = page.add_text_annot(
            fitz.Point(note_x, note_y),
            anomaly.description,
        )
        annot.set_colors(stroke=color)
        annot.update()

    def _search_term(self, page: fitz.Page, term: str) -> list:
        """Cherche un terme sur une page en essayant plusieurs variantes."""
        for variant in self._search_variants(term):
            rects = page.search_for(variant)
            if rects:
                return rects
        return []

    # ── Generateur de variantes ───────────────────

    @staticmethod
    def _search_variants(term: str) -> List[str]:
        """
        Genere des variantes de recherche pour une valeur financiere.

        Gere : separateurs de milliers (espace, virgule, point),
        notation negative (parentheses vs moins), suffixes monetaires,
        espaces insecables.
        """
        clean = term.strip()
        if not clean:
            return []

        variants = [clean]

        # Retirer les suffixes monetaires/unites
        for suffix in ("k€", "M€", "€", "k", "%", "pp"):
            if clean.endswith(suffix):
                stripped = clean[: -len(suffix)].strip()
                if stripped:
                    variants.append(stripped)
                break

        # Normalisation numerique : retirer les espaces (normaux et insecables)
        no_space = (
            clean.replace(" ", "")
            .replace("\u00a0", "")
            .replace("\u202f", "")
        )
        for suffix in ("k€", "M€", "€", "k", "%", "pp"):
            no_space = no_space.replace(suffix, "")
        if no_space and no_space not in variants:
            variants.append(no_space)

        # Virgule/point : variantes de format FR/EN
        if "," in clean:
            variants.append(clean.replace(",", "."))
            variants.append(clean.replace(",", " "))

        # Notation negative : -X <-> (X)
        if clean.startswith("-"):
            variants.append(f"({clean[1:]})")
        elif clean.startswith("(") and clean.endswith(")"):
            inner = clean[1:-1]
            variants.append(f"-{inner}")
            variants.append(inner)

        # Float -> int ("2100.0" -> "2100")
        try:
            val = float(
                no_space.replace(",", ".").replace("+", "")
            )
            int_val = int(val) if val == int(val) else None

            if int_val is not None:
                int_str = str(int_val)
                if int_str not in variants:
                    variants.append(int_str)

                # Variantes avec separateur de milliers pour les grands nombres
                abs_val = abs(int_val)
                if abs_val >= 1000:
                    # "2 100" (separateur espace — convention francaise)
                    formatted_fr = f"{abs_val:,}".replace(",", " ")
                    if int_val < 0:
                        formatted_fr = "-" + formatted_fr
                    if formatted_fr not in variants:
                        variants.append(formatted_fr)

                    # "(2 100)" pour les negatifs en notation comptable
                    if int_val < 0:
                        paren = f"({f'{abs_val:,}'.replace(',', ' ')})"
                        if paren not in variants:
                            variants.append(paren)

                    # "2,100" (separateur virgule — convention anglaise)
                    formatted_en = f"{abs_val:,}"
                    if int_val < 0:
                        formatted_en = "-" + formatted_en
                    if formatted_en not in variants:
                        variants.append(formatted_en)

        except (ValueError, OverflowError):
            pass

        # Deduplication en preservant l'ordre
        seen = set()
        unique = []
        for v in variants:
            v = v.strip()
            if v and v not in seen:
                seen.add(v)
                unique.append(v)

        return unique

    # ── Bandeau de statut ─────────────────────────

    @staticmethod
    def _add_page_banner(
        page: fitz.Page,
        status: str,
        anomaly_count: int,
    ):
        """
        Dessine un badge de statut colore en haut a droite de la page.

        Vert pour CLEAN, orange pour FLAGGED, rouge pour UNREADABLE.
        Le texte indique le nombre d'anomalies detectees.
        """
        page_rect = page.rect

        badge_w = min(200, page_rect.width * 0.22)
        badge_h = 24
        margin = 6

        badge_rect = fitz.Rect(
            page_rect.width - badge_w - margin,
            margin,
            page_rect.width - margin,
            margin + badge_h,
        )

        fill = BANNER_COLORS.get(status, BANNER_COLORS["CLEAN"])

        # Fond colore semi-transparent
        shape = page.new_shape()
        shape.draw_rect(badge_rect)
        shape.finish(fill=fill, color=None, fill_opacity=0.88)
        shape.commit(overlay=True)

        # Texte du badge
        if status == "CLEAN":
            label = "OK"
        elif status == "FLAGGED":
            label = f"{anomaly_count} anomalie(s)"
        else:
            label = "ILLISIBLE"

        text_rect = fitz.Rect(
            badge_rect.x0,
            badge_rect.y0 + 5,
            badge_rect.x1,
            badge_rect.y1,
        )
        page.insert_textbox(
            text_rect,
            label,
            fontsize=10,
            fontname="helv",
            color=(1, 1, 1),
            align=1,
        )
