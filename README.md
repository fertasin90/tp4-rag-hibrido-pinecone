# TP4 — Recuperación híbrida con Pinecone y LangChain

Módulo de recuperación sobre documentación técnica de Python. Combina búsqueda
semántica en Pinecone Serverless con BM25 y devuelve los cinco fragmentos mejor
posicionados. Incluye una evaluación por identificador de fragmento con
Precision@5 y Recall@5 para cinco preguntas de fuente conocida.

## Preparar el entorno

Probado en Windows, PowerShell y Python 3.12. requirements.txt fija las versiones
directas utilizadas en la ejecución incluida.

Desde la carpeta de este proyecto:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Completá las claves de OpenAI y Pinecone en .env. La plantilla incluye:

```dotenv
PINECONE_API_KEY=
OPENAI_API_KEY=
INDEX_NAME=tp4-rag-tecnico
PINECONE_NAMESPACE=tp4
```

La clave de Pinecone debe pertenecer al proyecto donde se creará o consultará el
índice. Las operaciones consumen recursos de las cuentas de los proveedores.
.gitignore excluye .env, el entorno y los archivos temporales del desarrollo.

## Replicar el índice y ejecutar

```powershell
.\.venv\Scripts\python.exe verificar_configuracion.py
.\.venv\Scripts\python.exe setup_index.py
.\.venv\Scripts\python.exe preparar_documentos.py
.\.venv\Scripts\python.exe cargar_documentos.py
.\.venv\Scripts\python.exe probar_busqueda.py
.\.venv\Scripts\python.exe evaluate.py
```

setup_index.py verifica si el índice existe y lo crea cuando hace falta. Configura
Serverless en AWS us-east-1, vectores de 1536 dimensiones y métrica cosine. Espera
a que esté listo y rechaza un índice existente incompatible. Carga y consulta usan
el mismo modelo de embeddings, text-embedding-3-small, con dimensión explícita 1536.

La carga se hace en lotes de 10, 10 y 7. OpenAIEmbeddings y PineconeVectorStore de
LangChain generan y suben los vectores. Cada registro conserva el contenido en
el metadato text, además de source, source_url, category, page, títulos y chunk_id.
page=0 significa que el Markdown carece de una página física. El identificador
depende del contenido y sus metadatos y se mantiene al repetir la misma carga.

La primera ejecución del contador de tokens puede descargar su vocabulario
público. Pinecone puede tardar unos segundos en reflejar una carga en las búsquedas.
Si se consulta inmediatamente después de cargar y faltan registros, esperá y
repetí la consulta.

Para usar otra pregunta:

```powershell
.\.venv\Scripts\python.exe probar_busqueda.py "¿Cómo guardar mensajes DEBUG en un archivo UTF-8?"
```

La salida muestra archivo, identificador del fragmento, sección, URL y extracto.
La preentrega implementa recuperación y evaluación. Los resultados son documentos
recuperados, que pueden alimentar una posterior etapa de generación de respuestas.

## Corpus y división estratégica

Se incluyen cinco secciones de la documentación oficial de Python 3.12, con su
fuente al inicio de cada archivo. Los documentos están en inglés y las preguntas
en español.

| Archivo | Tema | Fragmentos |
| --- | --- | ---: |
| data/archivos.md | Lectura, escritura y serialización | 4 |
| data/excepciones.md | Manejo de excepciones | 3 |
| data/fechas.md | strftime y strptime | 9 |
| data/json.md | API de serialización JSON | 3 |
| data/logging.md | Registro de eventos | 8 |
| Total | | 27 |

TextLoader carga el contenido. MarkdownHeaderTextSplitter separa por títulos y
conserva las secciones como metadatos. RecursiveCharacterTextSplitter divide las
secciones largas, priorizando párrafos y líneas, con máximo de 700 tokens medidos
con cl100k_base y overlap objetivo de 100. El solapamiento real puede ser menor
al respetar límites de secciones o párrafos; las secciones cortas quedan completas.

Los archivos incluidos permiten ejecutar el TP sin volver a descargar el corpus.
descargar_documentos.py documenta la extracción y permite repetirla, pero la web
oficial puede actualizarse. Una nueva descarga puede cambiar fragmentos y etiquetas.
La atribución y condiciones del material de Python figuran en FUENTES.md.

## Recuperador híbrido

RAGSystem construye dos recuperadores sobre el mismo corpus:

- PineconeVectorStore.as_retriever obtiene los cinco vecinos semánticos.
- BM25Retriever puntúa coincidencias léxicas y obtiene cinco candidatos locales.
- EnsembleRetriever combina rankings mediante Reciprocal Rank Fusion ponderado,
  con peso 0.4 para BM25 y 0.6 para Pinecone. Deduplica por chunk_id y devuelve top-5.

El procesamiento léxico conserva identificadores como json.dumps y ERR_4021. BM25
compara términos y no traduce las preguntas. La vía semántica permite comparar
significado entre español e inglés. Los pesos indicados provienen del ejemplo de
clase y se mantuvieron para esta ejecución.

## Evaluación y resultados

preguntas_evaluacion.json contiene cinco preguntas, los identificadores relevantes
y una justificación por etiqueta. Se considera relevante un fragmento con evidencia
directa para al menos una parte de la pregunta. Compartir archivo o mencionar una
función incidentalmente no basta. Las etiquetas son juicios revisables de desarrollo.

El evaluador compara identificadores, usando estas fórmulas:

- Precision@5 = fragmentos relevantes recuperados en top-5 / 5.
- Recall@5 = fragmentos relevantes recuperados en top-5 / total de relevantes etiquetados.

Si se obtienen menos de cinco resultados, Precision@5 conserva el denominador 5.
Los duplicados no suman aciertos adicionales. Una huella del corpus detecta cambios
en los fragmentos y exige revisar las etiquetas antes de volver a evaluar.

La ejecución real incluida en resultados_evaluacion.json produjo:

| Pregunta | Relevantes recuperados | Precision@5 | Recall@5 |
| --- | ---: | ---: | ---: |
| Archivo UTF-8 y with | 1/1 | 0.20 | 1.00 |
| json.dump y json.dumps | 3/3 | 0.60 | 1.00 |
| Varios tipos en except | 1/1 | 0.20 | 1.00 |
| Texto a fecha y conversión inversa | 3/3 | 0.60 | 1.00 |
| Logging DEBUG en archivo UTF-8 | 1/1 | 0.20 | 1.00 |
| Media por pregunta | | 0.36 | 1.00 |

Con estas etiquetas, 0.36 es el máximo posible de la media de Precision@5, dado
el número de relevantes de cada consulta. Las cinco consultas recuperaron toda
la evidencia etiquetada. En la pregunta de excepciones, el fragmento relevante
aparece tercero. Estas métricas no distinguen posiciones dentro del top-5.

El reporte incluye identificadores, extractos iniciales, URLs, tiempos y relevantes
no recuperados. Cada ejecución completa reemplaza el reporte. Este benchmark de
cinco preguntas es pequeño y de desarrollo; la consulta JSON se había inspeccionado
antes de fijar las etiquetas. Sus resultados no estiman rendimiento en preguntas
independientes ni calidad de respuestas generadas.

## Pruebas locales

```powershell
.\.venv\Scripts\python.exe -m unittest -v
.\.venv\Scripts\python.exe evaluate.py --validar
```

Las ocho pruebas usan clientes simulados para verificar lotes, repetición de IDs,
fallos de carga, fusión sin duplicados, límites y cálculos de métricas. No consumen
las APIs. --validar comprueba corpus y etiquetas sin medir recuperación real.
Puede requerir la descarga inicial del vocabulario de tokens.

## Reutilización y límites

Repetir la carga con los mismos documentos actualiza los mismos registros. La carga
actual no elimina IDs antiguos si se modifica o elimina contenido del corpus. Para
una nueva versión se puede usar un namespace distinto y actualizar la configuración
para carga y búsqueda. RAGSystem detecta IDs recuperados que no existen localmente,
pero esa comprobación no constituye una auditoría completa del namespace.

El paquete langchain-community instalado emite un aviso de deprecación. Se conserva
la versión utilizada para TextLoader y BM25Retriever de acuerdo con la integración
de este ejercicio. La configuración del índice y las dependencias directas están
documentadas para reproducir esta implementación.
