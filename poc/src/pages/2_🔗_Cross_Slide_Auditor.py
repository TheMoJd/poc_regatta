"""
Page de test isolé — Agent Cross-Slide Auditor

Permet de coller le markdown complet d'un document (toutes les pages)
et de lancer l'audit de cohérence inter-pages sans passer par l'OCR.
"""

import json
import logging
import sys
import time
from pathlib import Path

import streamlit as st
from dotenv import load_dotenv

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
sys.path.insert(0, str(Path(__file__).parent.parent.parent))
load_dotenv()

from src.agents.cross_checker import CrossSlideAuditor

st.set_page_config(
    page_title="Cross-Slide Auditor — Test",
    page_icon="🔗",
    layout="wide",
)

st.title("🔗 Cross-Slide Auditor — Test isolé")
st.markdown("Collez le markdown complet d'un document (toutes les pages) pour vérifier la **cohérence inter-pages**.")
st.divider()

# ── Input ─────────────────────────────────────────

EXAMPLE = """\
## Page 1

Performance historique — L'EBITDA combiné du Groupe s'élève à 136k€ en FY21.

| €k | FY20 | FY21 |
|---|---|---|
| CA | 925 | 2,896 |
| COGS | (232) | (841) |
| Marge brute | 693 | 2,055 |
| EBIT | 101 | 303 |
| D&A | (102) | (167) |
| EBITDA | (1) | 136 |
| Résultat net | (50) | (183) |

---

## Page 2

Eléments sous l'EBITDA — Le résultat net s'élève à (183)k€.

| €k | FY20 | FY21 |
|---|---|---|
| EBITDA | (1) | 140 |
| Résultat financier | (13) | (24) |
| Résultat exceptionnel | (36) | (294) |
| Résultat net | (50) | (183) |
"""

md_input = st.text_area(
    "Markdown complet du document",
    value=EXAMPLE,
    height=400,
    placeholder="Collez le markdown complet ici (toutes les pages)...",
    help="Collez le contenu .md issu de l'OCR. Les pages doivent être séparées par des titres (## Page N) ou des séparateurs (---).",
)

doc_id = st.text_input(
    "Identifiant du document (optionnel)",
    value="test_document",
    help="Utilisé pour identifier le document dans les logs.",
)

col_btn, col_info = st.columns([1, 3])
with col_btn:
    run = st.button("🔍 Lancer l'audit Cross-slide", type="primary", use_container_width=True)
with col_info:
    st.caption(
        "L'agent Gemini Pro analyse la cohérence entre toutes les pages en un seul appel. "
        "Résultat typique : 15–60s."
    )

# ── Audit ─────────────────────────────────────────

if run:
    if not md_input.strip():
        st.warning("Le markdown est vide.")
        st.stop()

    try:
        auditor = CrossSlideAuditor()
    except ValueError as e:
        st.error(f"Configuration manquante : {e}")
        st.info("Vérifiez que `GEMINI_API_KEY` est défini dans votre fichier `.env`.")
        st.stop()

    with st.spinner("Gemini Pro analyse la cohérence inter-pages..."):
        t0 = time.time()
        result = auditor.audit_document(md_input, document_id=doc_id)
        elapsed = time.time() - t0

    st.divider()

    # ── Résumé ────────────────────────────────────

    cross_refs = [f for f in result.findings if f.get("type") == "cross_reference"]
    errors = [f for f in result.findings if f.get("type") == "parse_error"]

    col1, col2, col3 = st.columns(3)
    col1.metric("Durée", f"{elapsed:.1f}s")
    col2.metric("Incohérences", len(cross_refs))
    col3.metric("Erreurs parsing", len(errors))

    if errors:
        st.error("❌ Le parsing de la réponse a échoué.")
    elif cross_refs:
        st.warning(f"⚠️ {len(cross_refs)} incohérence(s) détectée(s)")
    else:
        st.success(f"✅ {result.summary}")

    # ── Détails ───────────────────────────────────

    if result.findings:
        st.subheader("Résultats")
        for finding in result.findings:
            f_type = finding.get("type", "")
            if f_type == "cross_reference":
                pages = finding.get("pages", [])
                pages_str = ", ".join(str(p) for p in pages)
                st.markdown(
                    f"**:orange[CROSS-REF]** · pages {pages_str} · "
                    f"{finding.get('description', '')}"
                )
            elif f_type == "parse_error":
                st.markdown(
                    f"**:red[ERREUR]** · {finding.get('description', '')}"
                )

    # ── Debug ─────────────────────────────────────

    st.divider()

    with st.expander("📤 Réponse JSON brute de Gemini", expanded=False):
        if result.raw_response:
            try:
                formatted = json.dumps(json.loads(result.raw_response), indent=2, ensure_ascii=False)
                st.code(formatted, language="json")
            except (json.JSONDecodeError, TypeError):
                st.text(result.raw_response)
        else:
            st.info("Aucune réponse (prompt vide ?).")

    # ── Export JSON ───────────────────────────────

    st.divider()
    export = {
        "document_id": result.document_id,
        "summary": result.summary,
        "findings": result.findings,
        "elapsed_s": round(elapsed, 2),
    }
    st.download_button(
        label="📥 Télécharger le résultat JSON",
        data=json.dumps(export, indent=2, ensure_ascii=False),
        file_name=f"{doc_id}_cross_slide_audit.json",
        mime="application/json",
        use_container_width=True,
    )
