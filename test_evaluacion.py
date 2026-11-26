import unittest

from langchain_core.documents import Document

from evaluate import calcular_metricas, huella_corpus, validar_benchmark


class EvaluacionTests(unittest.TestCase):
    def test_ejemplo_de_las_diapositivas(self):
        resultado = calcular_metricas(["a", "x", "b", "y", "z"], {"a", "b", "c", "d"})
        self.assertEqual(resultado["precision_at_k"], 0.4)
        self.assertEqual(resultado["recall_at_k"], 0.5)

    def test_limite_duplicados_y_menos_resultados(self):
        self.assertEqual(calcular_metricas(["a", "a"], {"a"})["precision_at_k"], 0.2)
        self.assertEqual(calcular_metricas(["x"] * 5 + ["a"], {"a"})["recall_at_k"], 0)
        self.assertEqual(calcular_metricas([], {"a"})["recall_at_k"], 0)

    def test_recall_completo_no_exige_precision_uno(self):
        resultado = calcular_metricas(["a", "b", "c", "d", "e"], {"a"})
        self.assertEqual(resultado["recall_at_k"], 1)
        self.assertEqual(resultado["precision_at_k"], 0.2)

    def test_benchmark_detecta_corpus_modificado(self):
        documentos = [Document(page_content="texto", metadata={"chunk_id": "a"})]
        benchmark = {
            "huella_corpus": huella_corpus(documentos),
            "preguntas": [{
                "pregunta": f"Consulta {i}",
                "fragmentos_relevantes": [{"chunk_id": "a", "justificacion": "Evidencia"}],
            } for i in range(5)],
        }
        validar_benchmark(benchmark, documentos)
        documentos[0].metadata["chunk_id"] = "cambio"
        with self.assertRaises(ValueError):
            validar_benchmark(benchmark, documentos)


if __name__ == "__main__":
    unittest.main()
