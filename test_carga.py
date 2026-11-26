import unittest
from unittest.mock import Mock

from langchain_core.documents import Document

from cargar_documentos import cargar_lotes


class CargaTests(unittest.TestCase):
    def setUp(self):
        self.fragmentos = [
            Document(page_content=f"Contenido {numero}", metadata={"chunk_id": str(numero)})
            for numero in range(27)
        ]

    def test_lotes_y_repeticion_conservan_ids(self):
        almacen = Mock()
        self.assertEqual(cargar_lotes(self.fragmentos, almacen), 27)
        llamadas = almacen.add_documents.call_args_list
        self.assertEqual([len(c.kwargs["documents"]) for c in llamadas], [10, 10, 7])
        ids = [identificador for c in llamadas for identificador in c.kwargs["ids"]]
        self.assertEqual(ids, [str(n) for n in range(27)])
        almacen.reset_mock()
        cargar_lotes(self.fragmentos, almacen)
        repetidos = [i for c in almacen.add_documents.call_args_list for i in c.kwargs["ids"]]
        self.assertEqual(ids, repetidos)

    def test_fallo_detiene_la_carga(self):
        almacen = Mock()
        almacen.add_documents.side_effect = [None, RuntimeError("Fallo simulado")]
        with self.assertRaises(RuntimeError):
            cargar_lotes(self.fragmentos, almacen)
        self.assertEqual(almacen.add_documents.call_count, 2)


if __name__ == "__main__":
    unittest.main()
