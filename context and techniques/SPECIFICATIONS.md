# 🏗️ CAHIER DES CHARGES : AUDIT FINANCIER AUTOMATISÉ (POC HYBRIDE)

**Version :** 3.1 (Architecture MAKER - Mistral/Gemini — Parallèle)
**Date :** 06/03/2026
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
* **Layer 2 - Raisonnement (Le Cerveau) :** API **Google Gemini** (`gemini-3-flash-preview`).
    * *Rôle :* Exécution des micro-agents de vérification.
    * *Pourquoi ?* Fenêtre de contexte, rapidité et capacités de raisonnement logique + Code Execution pour l'audit mathématique déterministe.
* **Layer 3 - Orchestration :** **Python** (Scripts parallèles — `ThreadPoolExecutor`, max 10 workers).
    * *Rôle :* Glue code, soumission parallèle de tous les appels Gemini, parsing JSON structuré.
* **Layer 4 - Interface (Validation) :** **Streamlit**.
    * *Rôle :* UI pour upload du PDF et validation humaine des erreurs détectées.

---

## 3. WORKFLOW DE DONNÉES (PIPELINE)

Le traitement d'un fichier PDF suit ce pipeline **parallèle** :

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

### 🤖 Agent A : "Maths Auditor" ✅ Implémenté
* **Rôle :** Vérificateur arithmétique pur via génération de code Python (Gemini Code Execution).
* **Input :** Un tableau au format Markdown.
* **Output :** JSON structuré (`__AUDIT_JSON__` marker) avec listes `verifications` et `info`.
* **Règles métier validées par le client :**
  * Écart ≤ 1 sur le dernier chiffre affiché → PASS (arrondi comptable sur chiffres exacts)
  * Lignes "Variation" : comparer les valeurs absolues (signe inversible selon convention)
  * Variations en % → toujours `info` (jamais FAIL — effet d'amplification des arrondis)
  * `"-"` = 0, cellule vide = ignorer, `"n.a."` = info à vérifier manuellement

### 🤖 Agent B : "Semantic Auditor" ✅ Implémenté
* **Rôle :** Vérificateur de cohérence Texte/Chiffres + orthographe.
* **Input :** Page complète (texte narratif + tableaux) au format Markdown.
* **Output :** JSON avec `coherence` (PASS/FAIL/INFO) et `orthographe` (extrait + type, sans suggestion de correction).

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