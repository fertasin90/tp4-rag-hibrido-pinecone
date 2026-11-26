"""Genera embeddings y guarda documentos en Pinecone mediante LangChain."""

import logging
import os
from time import perf_counter

from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone

from preparar_documentos import preparar_documentos
from setup_index import DIMENSION, preparar_indice
from verificar_configuracion import main as verificar_configuracion

EMBEDDING_MODEL = "text-embedding-3-small"
BATCH_SIZE = 10
logger = logging.getLogger(__name__)


def cargar_lotes(fragmentos: list[Document], vectorstore: PineconeVectorStore) -> int:
    for inicio in range(0, len(fragmentos), BATCH_SIZE):
        lote = fragmentos[inicio:inicio + BATCH_SIZE]
        comienzo = perf_counter()
        numero = inicio // BATCH_SIZE + 1
        logger.info("Lote %d: generando embeddings y subiendo %d fragmentos", numero, len(lote))
        vectorstore.add_documents(
            documents=lote,
            ids=[fragmento.metadata["chunk_id"] for fragmento in lote],
            batch_size=BATCH_SIZE,
            embedding_chunk_size=BATCH_SIZE,
            async_req=False,
        )
        logger.info("Lote %d confirmado en %.2f segundos", numero, perf_counter() - comienzo)
    return len(fragmentos)


def main() -> None:
    verificar_configuracion()
    namespace = os.getenv("PINECONE_NAMESPACE", "").strip()
    if not namespace:
        raise ValueError("Completá PINECONE_NAMESPACE en .env para identificar los datos del TP.")
    fragmentos = preparar_documentos()
    cliente = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    nombre = os.environ["INDEX_NAME"].strip()
    preparar_indice(cliente, nombre)
    descripcion = cliente.describe_index(nombre)
    indice = cliente.Index(host=descripcion.host)
    try:
        embeddings = OpenAIEmbeddings(
            model=EMBEDDING_MODEL, dimensions=DIMENSION,
            chunk_size=BATCH_SIZE, request_timeout=30,
        )
        vectorstore = PineconeVectorStore(
            index=indice, embedding=embeddings, namespace=namespace, text_key="text"
        )
        cantidad = cargar_lotes(fragmentos, vectorstore)
        print(f"\nCarga confirmada: {cantidad} fragmentos.")
        print(f"Índice: {nombre} | Namespace: {namespace}")
        print("Pinecone puede tardar unos segundos en reflejar los cambios en las consultas.")
    finally:
        indice.close()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    main()
