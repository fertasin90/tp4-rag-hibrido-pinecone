import argparse
from time import perf_counter

from rag_system import RAGSystem


def main() -> None:
    parser = argparse.ArgumentParser(description="Inspeccionar los top-5 del recuperador híbrido.")
    parser.add_argument(
        "pregunta", nargs="?", default="¿Qué diferencia hay entre json.dump y json.dumps?"
    )
    argumentos = parser.parse_args()
    sistema = RAGSystem()
    try:
        inicio = perf_counter()
        resultados = sistema.buscar(argumentos.pregunta)
        print(f"\nPregunta: {argumentos.pregunta}")
        print(f"Resultados: {len(resultados)} | Tiempo: {perf_counter() - inicio:.2f} s")
        for posicion, documento in enumerate(resultados, start=1):
            datos = documento.metadata
            print(f"\n{posicion}. Archivo: {datos['source']}")
            print(f"Fragmento: {datos['chunk_id']}")
            secciones = [datos[k] for k in ("titulo", "seccion", "subseccion") if k in datos]
            print(f"Sección: {' > '.join(secciones)}")
            print(f"Fuente: {datos['source_url']}")
            print(f"Extracto inicial:\n{documento.page_content[:600]}")
    finally:
        sistema.cerrar()


if __name__ == "__main__":
    main()
