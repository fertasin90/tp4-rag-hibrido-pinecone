import unittest
from unittest.mock import Mock, patch

from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever

from rag_system import RAGSystem, palabras


class RecuperadorSimulado(BaseRetriever):
    documentos: list[Document]

    def _get_relevant_documents(self, query, *, run_manager):
        return self.documentos


class RecuperadorTests(unittest.TestCase):
    def test_fusion_sin_duplicados_y_limite_cinco(self):
        documentos = [
            Document(page_content=f"json.dumps ejemplo {n}", metadata={"chunk_id": str(n)})
            for n in range(8)
        ]
        indice = Mock()
        cliente = Mock()
        cliente.describe_index.return_value = Mock(
            dimension=1536, metric="cosine", status={"ready": True}, host="simulado"
        )
        cliente.Index.return_value = indice
        vectorstore = Mock()
        vectorstore.as_retriever.return_value = RecuperadorSimulado(documentos=documentos[:5])
        with (
            patch("rag_system.verificar_configuracion"),
            patch.dict("os.environ", {
                "PINECONE_NAMESPACE": "prueba", "PINECONE_API_KEY": "simulada",
                "INDEX_NAME": "prueba",
            }),
            patch("rag_system.preparar_documentos", return_value=documentos),
            patch("rag_system.Pinecone", return_value=cliente),
            patch("rag_system.OpenAIEmbeddings"),
            patch("rag_system.PineconeVectorStore", return_value=vectorstore),
        ):
            sistema = RAGSystem()
            try:
                resultados = sistema.buscar("json.dumps")
                ids = [d.metadata["chunk_id"] for d in resultados]
                self.assertEqual(len(ids), 5)
                self.assertEqual(len(set(ids)), 5)
                with self.assertRaises(ValueError):
                    sistema.buscar("  ")
            finally:
                sistema.cerrar()
        indice.close.assert_called_once()

    def test_identificadores_tecnicos(self):
        self.assertEqual(palabras("¿json.dumps o ERR_4021?"), ["json.dumps", "o", "err_4021"])


if __name__ == "__main__":
    unittest.main()
