"""Recuperación híbrida de fragmentos con Pinecone, BM25 y LangChain."""

import os
import re

from langchain_classic.retrievers import EnsembleRetriever
from langchain_community.retrievers import BM25Retriever
from langchain_core.documents import Document
from langchain_openai import OpenAIEmbeddings
from langchain_pinecone import PineconeVectorStore
from pinecone import Pinecone

from cargar_documentos import EMBEDDING_MODEL
from preparar_documentos import preparar_documentos
from setup_index import DIMENSION, METRIC
from verificar_configuracion import main as verificar_configuracion

TOP_K = 5


def palabras(texto: str) -> list[str]:
    # Conserva identificadores como json.dumps y códigos como ERR_4021.
    return re.findall(r"\w+(?:\.\w+)*", texto.lower())


class RAGSystem:
    def __init__(self):
        verificar_configuracion()
        namespace = os.getenv("PINECONE_NAMESPACE", "").strip()
        if not namespace:
            raise ValueError("Completá PINECONE_NAMESPACE en .env.")
        self.fragmentos = preparar_documentos()
        cliente = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
        descripcion = cliente.describe_index(os.environ["INDEX_NAME"].strip())
        if descripcion.dimension != DIMENSION or descripcion.metric != METRIC:
            raise ValueError("El índice necesita dimensión 1536 y métrica cosine.")
        if not descripcion.status["ready"]:
            raise ValueError("El índice todavía no está listo.")

        self.indice = cliente.Index(host=descripcion.host)
        try:
            self.vectorstore = PineconeVectorStore(
                index=self.indice,
                embedding=OpenAIEmbeddings(
                    model=EMBEDDING_MODEL, dimensions=DIMENSION, request_timeout=30
                ),
                namespace=namespace,
                text_key="text",
            )
            self.semantico = self.vectorstore.as_retriever(search_kwargs={"k": TOP_K})
            self.lexico = BM25Retriever.from_documents(
                self.fragmentos, preprocess_func=palabras
            )
            self.lexico.k = TOP_K
            self.hibrido = EnsembleRetriever(
                retrievers=[self.lexico, self.semantico],
                weights=[0.4, 0.6],
                id_key="chunk_id",
            )
        except Exception:
            self.indice.close()
            raise

    def buscar(self, pregunta: str) -> list[Document]:
        if not pregunta.strip():
            raise ValueError("Escribí una pregunta con contenido.")
        resultados = self.hibrido.invoke(pregunta)[:TOP_K]
        ids_locales = {f.metadata["chunk_id"] for f in self.fragmentos}
        for resultado in resultados:
            if resultado.metadata.get("chunk_id") not in ids_locales:
                raise ValueError(
                    "Pinecone contiene fragmentos que no coinciden con los documentos "
                    "locales. Revisá el namespace y la carga antes de evaluar."
                )
        return resultados

    def cerrar(self) -> None:
        self.indice.close()
