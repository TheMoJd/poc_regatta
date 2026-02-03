# 🏗️ CAHIER DES CHARGES : AUDIT FINANCIER AUTOMATISÉ (POC HYBRIDE)

**Version :** 3.0 (Architecture MAKER - Mistral/Gemini)
**Date :** 02/02/2026
**Objectif :** Automatiser le contrôle qualité de slides financières (PDF) avec < 3% de faux positifs.

---

## 1. CONTEXTE ET OBJECTIFS

### 1.1 La Mission
Développer un Proof of Concept (POC) capable d'analyser des présentations financières (P&L, Bilans, Waterfalls) au format PDF pour détecter :
1.  Les erreurs mathématiques (Sommes, Deltas, Ratios).
2.  Les incohérences sémantiques (Texte vs Chiffres).
3.  Les ruptures de continuité entre les slides (Cross-referencing).

### 1.2 La Contrainte "Qualité"
* **Seuil critique :** Le taux de faux positifs doit être inférieur à **3%**.
* **Stratégie :** Une erreur ne doit être signalée que si elle est confirmée par calcul ou contradiction flagrante. En cas de doute (OCR flou, donnée manquante), le système doit s'abstenir ou signaler "Non vérifiable" (Code Violet).

---

## 2. ARCHITECTURE TECHNIQUE (HYBRIDE)

Le projet repose sur l'architecture **MAKER** (Massively Decomposed Agentic Processes) pour éviter les hallucinations des LLM monolithiques.

### 2.1 La Stack "Best-of-Breed"
* **Layer 1 - Extraction (Les Yeux) :** API **Mistral OCR**.
    * *Rôle :* Conversion haute fidélité du PDF en Markdown structuré.
    * *Pourquoi ?* Supériorité actuelle sur l'extraction des tableaux financiers complexes.
* **Layer 2 - Raisonnement (Le Cerveau) :** API **Google Gemini 1.5 Pro**.
    * *Rôle :* Exécution des micro-agents de vérification.
    * *Pourquoi ?* Fenêtre de contexte, rapidité et capacités de raisonnement logique.
* **Layer 3 - Orchestration :** **Python** (Scripts séquentiels).
    * *Rôle :* Glue code, gestion des appels API, parsing JSON.
* **Layer 4 - Interface (Validation) :** **Streamlit**.
    * *Rôle :* UI pour upload du PDF et validation humaine des erreurs détectées.

---

## 3. WORKFLOW DE DONNÉES (PIPELINE)

Le traitement d'un fichier PDF suit ce pipeline séquentiel strict :

1.  **INGESTION :** Upload PDF -> Envoi à Mistral OCR API.
2.  **STRUCTURATION :** Réception du Markdown -> Parsing Python pour séparer :
    * Les blocs "Tableaux" (convertis en structure pandas/csv-like).
    * Les blocs "Texte Narratif".
3.  **AUDIT PARALLÈLE (AGENTS) :** Lancement des Micro-Agents Gemini sur les données structurées.
4.  **CONSENSUS & FILTRAGE :** L'Agent "Juge" analyse les alertes brutes et élimine les faux positifs (ex: erreurs d'arrondi < 1k€).
5.  **REPORTING :** Génération d'un rapport JSON/Markdown final pour l'UI.

---

## 4. SPÉCIFICATIONS DES MICRO-AGENTS (GEMINI PRO)

Chaque agent est une fonction stateless.

### 🤖 Agent A : "Maths Auditor"
* **Rôle :** Vérificateur arithmétique pur.
* **Input :** Un tableau au format Markdown.
* **Instruction Système :**
    > "Tu es un auditeur financier expert. Ta tâche est de vérifier la cohérence mathématique de ce tableau.
    > 1. Identifie les relations (Sommes verticales, Opérations horizontales, Ratios).
    > 2. **NE CALCULE PAS DE TÊTE.** Génère un script Python qui parse les valeurs et fait les `assert`.
    > 3. Si une assertion échoue (écart > 1 unité), signale une `MATH_ERROR` avec la valeur calculée vs affichée."
* **Output attendu :** Liste d'erreurs JSON.

### 🤖 Agent B : "Semantic Auditor"
* **Rôle :** Vérificateur de cohérence Texte/Donnée.
* **Input :** Texte narratif + Tableau associé (Markdown).
* **Instruction Système :**
    > "Extrais toutes les affirmations chiffrées du texte (ex: 'EBITDA de 136k€').
    > Cherche la valeur correspondante dans le tableau.
    > Compare-les. Si discordance (hors arrondis), signale une `SEMANTIC_ERROR`."

### 🤖 Agent C : "Cross-Check Auditor"
* **Rôle :** Gardien de la cohérence inter-slides.
* **Input :** KPIs clés de la page actuelle + State JSON (KPIs des pages précédentes).
* **Instruction Système :**
    > "Vérifie si le 'Résultat Net' ou l''EBITDA' de cette page est cohérent avec les valeurs stockées dans le State.
    > Si nouvelle valeur pour une même année : Alerte si écart."

### 🤖 Agent D : "The Judge" (Meta-Agent)
* **Rôle :** Filtre anti-bruit.
* **Input :** Liste brute des erreurs des Agents A, B, C.
* **Instruction Système :**
    > "Analyse ces erreurs.
    > - Si l'erreur est < 2 unités (probable arrondi) -> **REJETTE**.
    > - Si l'erreur Maths est contredite par le texte (le texte confirme le chiffre du tableau) -> Classifie en **LOW_CONFIDENCE** (suspicion erreur OCR).
    > - Sinon -> Valide en **HIGH_SEVERITY**."

---

## 5. FORMAT DES LIVRABLES (OUTPUT)

### 5.1 Structure du Rapport d'Audit (JSON)
L'application doit générer un objet JSON standardisé pour le frontend :

```json
{
  "document_id": "doc_123",
  "audit_date": "2026-02-02",
  "pages": [
    {
      "page_number": 1,
      "status": "FLAGGED",
      "anomalies": [
        {
          "id": "err_1",
          "category": "MATH",
          "severity": "CRITICAL",
          "description": "Incohérence EBITDA",
          "context": "Tableau P&L Combiné",
          "evidence": {
            "formula": "EBIT + D&A",
            "expected": 470,
            "found": 136
          }
        }
      ]
    }
  ]
}