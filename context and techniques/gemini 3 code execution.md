Exécution de code

Pour voir des exemples d'exécution de code, exécutez les notebooks suivants dans l'environnement de votre choix :

"Introduction à la génération et à l'exécution de code Python avec Gemini 2.0" :

Ouvrir dans Colab | Ouvrir dans Colab Enterprise | Ouvrir dans Vertex AI Workbench | Afficher sur GitHub

"Présentation de la vision agentive Gemini" :

Ouvrir dans Colab | Ouvrir dans Colab Enterprise | Ouvrir dans Vertex AI Workbench | Afficher sur GitHub

La fonctionnalité d'exécution de code de l'API Gemini permet au modèle de générer et d'exécuter du code Python ainsi que d'apprendre des résultats de façon itérative jusqu'à ce qu'il parvienne à une sortie finale. Vous pouvez vous servir de cette fonctionnalité pour créer des applications qui bénéficient d'un raisonnement basé sur du code et qui produisent des sorties textuelles. Par exemple, vous pouvez utiliser l'exécution de code dans une application qui résout des équations ou traite du texte.

L'API Gemini fournit l'exécution de code en tant qu'outil, tout comme l'appel de fonction. Ainsi, une fois que vous l'avez ajoutée en tant qu'outil, le modèle décide quand l'utiliser.

L'environnement d'exécution du code inclut les bibliothèques suivantes. Vous ne pouvez pas installer vos propres bibliothèques.

Altair
Chess
Cv2
Matplotlib
Mpmath
NumPy
Pandas
Pdfminer
Reportlab
Seaborn
sklearn
Statsmodels
Striprtf
SymPy
Tabulate
Modèles compatibles
Les modèles suivants sont compatibles avec l'exécution de code :

Gemini 3 Flash preview
Gemini 3 Pro preview
Gemini 2.5 Pro
Gemini 2.5 Flash preview
Gemini 2.5 Flash-Lite preview
Gemini 2.5 Flash
Gemini 2.5 Flash-Lite
Gemini 2.0 Flash avec l'API Live preview
Gemini 2.0 Flash
Premiers pas avec l'exécution de code
Cette section suppose que vous avez suivi les étapes de configuration décrites dans le guide de démarrage rapide de l'API Gemini.

Activer l'exécution de code
Vous pouvez activer l'exécution de code par le modèle en l'ajoutant à la liste tools lors de la configuration du modèle :

Python
Go
Node.js
Java
REST
Installer


pip install --upgrade google-genai
Pour en savoir plus, consultez la documentation de référence du SDK.

Définissez des variables d'environnement pour utiliser le SDK Gen AI avec Vertex AI :



# Replace the `GOOGLE_CLOUD_PROJECT` and `GOOGLE_CLOUD_LOCATION` values
# with appropriate values for your project.
export GOOGLE_CLOUD_PROJECT=GOOGLE_CLOUD_PROJECT
export GOOGLE_CLOUD_LOCATION=global
export GOOGLE_GENAI_USE_VERTEXAI=True



from google import genai
from google.genai.types import (
    HttpOptions,
    Tool,
    ToolCodeExecution,
    GenerateContentConfig,
)

client = genai.Client(http_options=HttpOptions(api_version="v1"))
model_id = "gemini-2.5-flash"

code_execution_tool = Tool(code_execution=ToolCodeExecution())
response = client.models.generate_content(
    model=model_id,
    contents="Calculate 20th fibonacci number. Then find the nearest palindrome to it.",
    config=GenerateContentConfig(
        tools=[code_execution_tool],
        temperature=0,
    ),
)
print("# Code:")
print(response.executable_code)
print("# Outcome:")
print(response.code_execution_result)

# Example response:
# # Code:
# def fibonacci(n):
#     if n <= 0:
#         return 0
#     elif n == 1:
#         return 1
#     else:
#         a, b = 0, 1
#         for _ in range(2, n + 1):
#             a, b = b, a + b
#         return b
#
# fib_20 = fibonacci(20)
# print(f'{fib_20=}')
#
# # Outcome:
# fib_20=6765
Utiliser l'exécution de code dans le chat
Vous pouvez également utiliser l'exécution de code dans un chat.

REST


curl -X POST \
-H "Authorization: Bearer $(gcloud auth print-access-token)" \
-H "Content-Type: application/json" \
https://aiplatform.googleapis.com/v1/projects/test-project/locations/global/publishers/google/models/gemini-2.0-flash-001:generateContent -d \
$'{
    "tools": [{'code_execution': {}}],
    "contents": [
      {
        "role": "user",
        "parts": {
          "text": "Can you print \"Hello world!\"?"
        }
      },
      {
        "role": "model",
        "parts": [
          {
            "text": ""
          },
          {
            "executable_code": {
              "language": "PYTHON",
              "code": "\nprint(\"hello world!\")\n"
            }
          },
          {
            "code_execution_result": {
              "outcome": "OUTCOME_OK",
              "output": "hello world!\n"
            }
          },
          {
            "text": "I have printed \"hello world!\" using the provided python code block. \n"
          }
        ],
      },
      {
        "role": "user",
        "parts": {
          "text": "What is the sum of the first 50 prime numbers? Generate and run code for the calculation, and make sure you get all 50."
        }
      }
    ]
  }'
(Gemini 3 Flash uniquement) Utiliser la vision agentive
Important : Cette fonctionnalité n'est disponible que lorsque vous utilisez Gemini 3 Flash.
Gemini 3 Flash peut écrire et exécuter du code Python pour manipuler et inspecter activement des images. Cette fonctionnalité s'appelle Agentic Vision.

Vous pouvez utiliser Agentic Vision pour :

Zoomer et inspecter les images : détecter quand les détails sont trop petits (par exemple, lire un indicateur loin de la caméra) et écrire du code pour recadrer et réexaminer la zone à une résolution plus élevée.

Remarque : Le modèle écrit automatiquement du code pour faire un zoom avant sur les petits détails. Toutefois, pour les autres tâches, vous devez explicitement demander au modèle d'écrire du code. Par exemple, utilisez des requêtes telles que "écris du code pour compter le nombre d'engrenages" ou "fais pivoter cette image pour la mettre à l'endroit".
Mathématiques visuelles : effectuez des calculs en plusieurs étapes à l'aide de code (par exemple, en additionnant les lignes d'un reçu).

Annotation d'images : annotez des images pour répondre à des questions, par exemple en dessinant des flèches entre des objets pour montrer les relations.

Pour utiliser Agentic Vision, activez l'exécution du code lorsque vous configurez le modèle, puis envoyez une requête avec une image à inspecter :

Python


# Example input image
image_path = "https://storage.googleapis.com/cloud-samples-data/generative-ai/image/chips.jpeg"
image_bytes = requests.get(image_path).content
image = types.Part.from_bytes(
  data=image_bytes, mime_type="image/jpeg"
)

response = client.models.generate_content(
    model=MODEL_ID,
    contents=[image, "Locate the ESMT chip. What are the numbers on the chip?"],
    config=types.GenerateContentConfig(
        tools=[types.Tool(code_execution=types.ToolCodeExecution)]
    ),
)

Exécution de code ou appel de fonction
L'exécution de code et l'appel de fonction sont des fonctionnalités similaires :

L'exécution de code permet au modèle d'exécuter du code dans le backend de l'API au sein d'un environnement fixe et isolé.
L'appel de fonction permet d'exécuter les fonctions demandées par le modèle, dans l'environnement de votre choix.
En général, il est préférable d'utiliser l'exécution de code si elle peut gérer votre cas d'utilisation. L'exécution de code est plus simple à utiliser (il suffit de l'activer) et se résout en une seule requête GenerateContent. L'appel de fonction nécessite une requête GenerateContent supplémentaire pour renvoyer la sortie de chaque appel de fonction.

Dans la plupart des cas, vous devez utiliser l'appel de fonction si vous devez exécuter vos propres fonctions en local, et l'exécution de code si vous souhaitez que l'API écrive et exécute du code Python, et renvoie le résultat.

Facturation
L'exécution de code à partir de l'API Gemini n'entraîne aucuns frais supplémentaires. Vous serez facturé au tarif actuel des jetons d'entrée et de sortie en fonction du modèle Gemini que vous utilisez.

Voici quelques autres points à connaître concernant la facturation de l'exécution du code :

Vous ne serez facturé qu'une seule fois pour les jetons d'entrée que vous transmettez au modèle et les jetons d'entrée intermédiaires générés par l'outil d'exécution de code.
Vous êtes facturé pour les jetons de sortie finaux qui vous sont renvoyés dans la réponse de l'API.
Diagramme du flux de facturation pour l&#39;utilisation de l&#39;outil d&#39;exécution du code, comme décrit dans le texte ci-dessous.

Vous êtes facturé au tarif actuel des jetons d'entrée et de sortie en fonction du modèle Gemini que vous utilisez.
Si Gemini utilise l'exécution de code pour générer votre réponse, le prompt d'origine, le code généré et le résultat du code exécuté sont désignés comme des jetons intermédiaires et sont facturés en tant que jetons d'entrée.
Gemini génère ensuite un résumé et renvoie le code généré, le résultat du code exécuté et le résumé final. Ils sont facturés en tant que jetons de sortie.
L'API Gemini inclut un nombre de jetons intermédiaires dans la réponse de l'API. Vous pouvez ainsi suivre tous les jetons d'entrée supplémentaires au-delà de ceux transmis dans votre prompt initial.
Le code généré peut inclure des sorties textuelles et multimodales, comme des images.

Limites
Le modèle ne peut que générer et exécuter du code. Il ne peut pas renvoyer d'autres artefacts tels que des fichiers multimédias.
L'outil d'exécution de code n'accepte pas les URI de fichier en tant qu'entrée/sortie. Toutefois, il accepte l'entrée de fichier et la sortie de graphique en tant qu'octets intégrés. Grâce à ces fonctionnalités d'entrée et de sortie, vous pouvez importer des fichiers CSV et des fichiers texte, poser des questions sur les fichiers et générer des graphiques Matplotlib dans le résultat de l'exécution du code. Les types MIME compatibles pour les octets intégrés sont .cpp, .csv, .java, .jpeg, .js, .png, .py, .ts et .xml.
L'exécution du code peut durer au maximum 30 secondes avant l'expiration du délai.
Dans certains cas, l'activation de l'exécution du code peut entraîner des régressions dans d'autres domaines de la sortie du modèle (par exemple, l'écriture d'une histoire).
