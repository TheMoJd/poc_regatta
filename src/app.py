"""
Financial Audit POC - Streamlit Application

This application provides a web interface for:
1. Uploading financial PDF documents
2. Extracting content using Mistral OCR API
3. Displaying structured results (text + tables)
4. Downloading the extracted markdown
"""

import streamlit as st
import sys
import os

# Add src to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
from extractors.mistral_client import MistralOCRClient

# Load environment variables
load_dotenv()

# Page configuration
st.set_page_config(
    page_title="Financial Audit POC",
    page_icon="🛡️",
    layout="wide"
)

# Title
st.title("🛡️ Financial Audit POC")
st.markdown("**Extraction OCR de documents financiers via Mistral API**")
st.divider()

# Sidebar for settings
with st.sidebar:
    st.header("Configuration")
    table_format = st.selectbox(
        "Format des tableaux",
        options=["markdown", "html", None],
        index=0,
        help="Format de sortie pour les tableaux extraits"
    )
    include_images = st.checkbox("Inclure les images", value=False)
    st.divider()
    st.caption("POC Financial Audit - Layer 1: Extraction")

# Main content
uploaded_file = st.file_uploader(
    "📄 Uploadez un PDF financier",
    type=["pdf"],
    help="Formats supportés: PDF uniquement"
)

if uploaded_file:
    st.success(f"Fichier chargé: **{uploaded_file.name}** ({uploaded_file.size / 1024:.1f} KB)")

    # Extract button
    if st.button("🚀 Lancer l'extraction OCR", type="primary", use_container_width=True):
        try:
            # Initialize client
            with st.spinner("Initialisation du client Mistral OCR..."):
                client = MistralOCRClient()

            # Process extraction
            with st.spinner("Extraction en cours... Cela peut prendre quelques secondes."):
                result = client.extract_from_bytes(
                    file_bytes=uploaded_file.read(),
                    filename=uploaded_file.name,
                    table_format=table_format,
                    include_images=include_images
                )

            # Store result in session state
            st.session_state["extraction_result"] = result
            st.session_state["client"] = client
            st.session_state["filename"] = uploaded_file.name

        except ValueError as e:
            st.error(f"Erreur de configuration: {e}")
        except Exception as e:
            st.error(f"Erreur lors de l'extraction: {e}")

# Display results if available
if "extraction_result" in st.session_state:
    result = st.session_state["extraction_result"]
    client = st.session_state["client"]
    filename = st.session_state["filename"]

    st.divider()

    if result["status"] == "error":
        st.error(f"Erreur OCR: {result.get('error', 'Erreur inconnue')}")
    else:
        # Summary metrics
        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Pages", result["metadata"].get("total_pages", 0))
        with col2:
            st.metric("Tableaux", len(result.get("tables", [])))
        with col3:
            st.metric("Images", len(result.get("images", [])))

        st.divider()

        # Display pages
        st.header("📊 Contenu extrait")

        for page in result["pages"]:
            with st.expander(f"📄 Page {page['page_number']}", expanded=(page['page_number'] == 1)):
                # Text content
                if page.get("content"):
                    st.markdown("**Texte:**")
                    st.markdown(page["content"])
                else:
                    st.info("Aucun texte narratif sur cette page")

                # Tables
                if page.get("tables"):
                    st.markdown("---")
                    st.markdown(f"**Tableaux ({len(page['tables'])}):**")
                    for table in page["tables"]:
                        with st.container():
                            st.code(table["content"], language="markdown")

        # Download button
        st.divider()
        md_content = client.to_markdown(result)
        st.download_button(
            label="📥 Télécharger le Markdown",
            data=md_content,
            file_name=f"{filename.replace('.pdf', '')}_extraction.md",
            mime="text/markdown",
            use_container_width=True
        )

else:
    # Instructions when no file uploaded
    st.info("👆 Uploadez un fichier PDF pour commencer l'extraction")

    with st.expander("ℹ️ Comment ça marche ?"):
        st.markdown("""
        1. **Upload** - Sélectionnez un PDF financier (P&L, Bilan, etc.)
        2. **Extraction** - L'API Mistral OCR analyse le document
        3. **Résultats** - Le texte et les tableaux sont affichés
        4. **Export** - Téléchargez le résultat en Markdown

        **Architecture MAKER:**
        - Layer 1: Extraction (Mistral OCR) ✅
        - Layer 2: Agents d'audit (Gemini) - À venir
        - Layer 3: Orchestration (Python)
        - Layer 4: Interface (Streamlit) ✅
        """)
