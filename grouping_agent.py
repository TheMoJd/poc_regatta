"""
Grouping Agent - Le Stratège
ÉTAPE 1 du pipeline d'audit financier automatisé.

Ce script analyse un PDF financier avec Gemini 3 Pro pour déterminer
comment grouper les pages selon la continuité des tableaux et contenus.

Utilise le nouveau SDK google.genai (remplace google.generativeai déprécié)
"""

import os
import sys
import time
import json
from dotenv import load_dotenv
from google import genai
from google.genai import types

# Charger les variables d'environnement depuis .env
load_dotenv()

# ============================================================
# CONFIGURATION - Modifier le chemin du PDF ici pour tester
# ============================================================
PDF_PATH = "Slides de tests.pdf"


def wait_for_file_active(client, file, timeout: int = 120, poll_interval: int = 5) -> bool:
    """
    Attend que le fichier uploadé soit traité et passe à l'état ACTIVE.
    
    Args:
        client: Le client genai
        file: L'objet fichier retourné par client.files.upload()
        timeout: Temps maximum d'attente en secondes
        poll_interval: Intervalle entre les vérifications en secondes
    
    Returns:
        True si le fichier est actif, False sinon
    """
    start_time = time.time()
    
    while time.time() - start_time < timeout:
        file = client.files.get(name=file.name)
        
        if file.state.name == "ACTIVE":
            print(f"✅ Fichier traité avec succès: {file.display_name}")
            return True
        elif file.state.name == "FAILED":
            print(f"❌ Échec du traitement du fichier: {file.display_name}")
            return False
        
        print(f"⏳ Traitement en cours... (état: {file.state.name})")
        time.sleep(poll_interval)
    
    print(f"⚠️ Timeout atteint après {timeout} secondes")
    return False


def analyze_pdf_grouping(pdf_path: str) -> dict:
    """
    Analyse un PDF financier et retourne les groupements de pages.
    
    Args:
        pdf_path: Chemin vers le fichier PDF à analyser
    
    Returns:
        Dictionnaire contenant les groupes de pages
    """
    # Vérification de la clé API
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        raise EnvironmentError(
            "❌ Variable d'environnement GEMINI_API_KEY non définie.\n"
            "Définissez-la avec: set GEMINI_API_KEY=votre_clé (Windows)"
        )
    
    # Vérification du fichier
    if not os.path.exists(pdf_path):
        raise FileNotFoundError(f"❌ Fichier non trouvé: {pdf_path}")
    
    if not pdf_path.lower().endswith(".pdf"):
        raise ValueError(f"❌ Le fichier doit être un PDF: {pdf_path}")
    
    # Création du client avec la clé API
    client = genai.Client(api_key=api_key)
    
    print(f"📄 Upload du fichier: {pdf_path}")
    
    # Upload du PDF via la File API (nouveau SDK)
    uploaded_file = client.files.upload(file=pdf_path)
    
    print(f"📤 Fichier uploadé: {uploaded_file.name}")
    
    # Attente que le fichier soit traité
    if not wait_for_file_active(client, uploaded_file):
        raise RuntimeError("❌ Le fichier n'a pas pu être traité par l'API")
    
    # Chargement du prompt depuis le fichier externe
    prompt_path = os.path.join(os.path.dirname(__file__), "prompts", "grouping_prompt.txt")
    
    if not os.path.exists(prompt_path):
        raise FileNotFoundError(f"❌ Fichier prompt non trouvé: {prompt_path}")
    
    with open(prompt_path, "r", encoding="utf-8") as f:
        prompt = f.read()

    print("🤖 Analyse en cours avec Gemini 3 Pro...")
    
    # Génération de la réponse (nouveau SDK)
    response = client.models.generate_content(
        model="gemini-3-pro-preview",
        contents=[
            types.Content(
                parts=[
                    types.Part.from_uri(file_uri=uploaded_file.uri, mime_type="application/pdf"),
                    types.Part.from_text(text=prompt)
                ]
            )
        ],
        config=types.GenerateContentConfig(
            temperature=1.0,  # Recommandé pour Gemini 3
            response_mime_type="application/json",
            thinking_config=types.ThinkingConfig(thinking_level="high")
        )
    )
    
    # Nettoyage du fichier uploadé
    try:
        client.files.delete(name=uploaded_file.name)
        print("🗑️ Fichier temporaire supprimé de l'API")
    except Exception as e:
        print(f"⚠️ Impossible de supprimer le fichier temporaire: {e}")
    
    # Parsing de la réponse JSON
    try:
        result = json.loads(response.text)
        return result
    except json.JSONDecodeError as e:
        print(f"⚠️ Réponse brute du modèle: {response.text}")
        raise ValueError(f"❌ Réponse JSON invalide du modèle: {e}")


def main():
    """Point d'entrée principal du script."""
    # Utilise l'argument CLI si fourni, sinon la variable PDF_PATH
    if len(sys.argv) >= 2:
        pdf_path = sys.argv[1]
    else:
        pdf_path = PDF_PATH
        print(f"ℹ️ Aucun argument fourni, utilisation de PDF_PATH: {pdf_path}")
    
    try:
        print("=" * 60)
        print("🔍 GROUPING AGENT - Le Stratège")
        print("=" * 60)
        
        result = analyze_pdf_grouping(pdf_path)
        
        print("\n" + "=" * 60)
        print("📊 RÉSULTAT DE L'ANALYSE")
        print("=" * 60)
        
        # Affichage formaté du résultat
        print(json.dumps(result, indent=2, ensure_ascii=False))
        
        # Résumé
        if "groups" in result:
            total_groups = len(result["groups"])
            total_pages = sum(len(g) for g in result["groups"])
            print(f"\n📈 Résumé: {total_pages} pages organisées en {total_groups} groupes")
        
        return result
        
    except (EnvironmentError, FileNotFoundError, ValueError, RuntimeError) as e:
        print(f"\n{e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Erreur inattendue: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
