"""Evalúa recuperación a nivel de fragmento contra un benchmark revisado."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from langchain_core.documents import Document

from preparar_documentos import preparar_documentos
from rag_system import RAGSystem, TOP_K

ROOT = Path(__file__).resolve().parent


def huella_corpus(fragmentos: list[Document]) -> str:
    ids = sorted(f.metadata["chunk_id"] for f in fragmentos)
    return sha256("\n".join(ids).encode("utf-8")).hexdigest()


def validar_benchmark(benchmark: dict, fragmentos: list[Document]) -> None:
    if benchmark["huella_corpus"] != huella_corpus(fragmentos):
        raise ValueError("Cambió el corpus o su división. Revisá las etiquetas del benchmark.")
    preguntas = benchmark["preguntas"]
    if len(preguntas) != 5 or len({p["pregunta"] for p in preguntas}) != 5:
        raise ValueError("El benchmark debe contener cinco preguntas diferentes.")
    ids_corpus = {f.metadata["chunk_id"] for f in fragmentos}
    for pregunta in preguntas:
        etiquetas = pregunta["fragmentos_relevantes"]
        ids = [etiqueta["chunk_id"] for etiqueta in etiquetas]
        if not ids or len(ids) != len(set(ids)) or not set(ids).issubset(ids_corpus):
            raise ValueError("Las etiquetas deben identificar fragmentos existentes y únicos.")
        if any(not etiqueta["justificacion"].strip() for etiqueta in etiquetas):
            raise ValueError("Cada etiqueta necesita una justificación de relevancia.")


def calcular_metricas(recuperados: list[str], relevantes: set[str], k: int = TOP_K) -> dict:
    if k <= 0 or not relevantes:
        raise ValueError("k debe ser positivo y debe existir evidencia relevante.")
    aciertos = len(set(recuperados[:k]) & relevantes)
    return {
        "aciertos": aciertos,
        "relevantes_totales": len(relevantes),
        "precision_at_k": aciertos / k,
        "recall_at_k": aciertos / len(relevantes),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Precision@5 y Recall@5 del RAG híbrido.")
    parser.add_argument(
        "--validar", action="store_true",
        help="Comprueba corpus y etiquetas localmente, sin consultar servicios.",
    )
    argumentos = parser.parse_args()
    benchmark = json.loads((ROOT / "preguntas_evaluacion.json").read_text(encoding="utf-8"))
    if argumentos.validar:
        fragmentos = preparar_documentos()
        validar_benchmark(benchmark, fragmentos)
        print(f"Benchmark válido: 5 preguntas sobre {len(fragmentos)} fragmentos.")
        print("Esta validación no mide la calidad de la búsqueda real.")
        return

    # Validamos las etiquetas antes de conectar o consumir la API.
    validar_benchmark(benchmark, preparar_documentos())
    sistema = RAGSystem()
    informe = []
    try:
        for numero, pregunta in enumerate(benchmark["preguntas"], start=1):
            relevantes = {e["chunk_id"] for e in pregunta["fragmentos_relevantes"]}
            inicio = perf_counter()
            documentos = sistema.buscar(pregunta["pregunta"])
            segundos = perf_counter() - inicio
            ids = [d.metadata["chunk_id"] for d in documentos]
            metricas = calcular_metricas(ids, relevantes)
            print(f"\n{numero}. {pregunta['pregunta']}")
            print(f"Recuperados: {len(ids)} | Relevantes encontrados: {metricas['aciertos']}/{len(relevantes)}")
            print(f"Precision@5: {metricas['precision_at_k']:.2f} | Recall@5: {metricas['recall_at_k']:.2f}")
            resultados = []
            for posicion, documento in enumerate(documentos, start=1):
                metadatos = documento.metadata
                relevante = metadatos["chunk_id"] in relevantes
                print(f"  {posicion}. {metadatos['source']} | Relevante: {relevante}")
                resultados.append({
                    "posicion": posicion,
                    "source": metadatos["source"],
                    "source_url": metadatos["source_url"],
                    "chunk_id": metadatos["chunk_id"],
                    "extracto": documento.page_content[:600],
                    "relevante": relevante,
                })
            informe.append({
                "pregunta": pregunta["pregunta"], **metricas,
                "segundos": segundos,
                "ids_relevantes_no_recuperados": sorted(relevantes - set(ids)),
                "resultados": resultados,
            })
    finally:
        sistema.cerrar()

    resumen = {
        "precision_at_5_media": sum(r["precision_at_k"] for r in informe) / len(informe),
        "recall_at_5_media": sum(r["recall_at_k"] for r in informe) / len(informe),
    }
    print(f"\nMedia de Precision@5: {resumen['precision_at_5_media']:.2f}")
    print(f"Media de Recall@5: {resumen['recall_at_5_media']:.2f}")
    salida = ROOT / "resultados_evaluacion.json"
    temporal = salida.with_suffix(".tmp")
    temporal.write_text(json.dumps({
        "huella_corpus": benchmark["huella_corpus"],
        "k": TOP_K,
        "pesos": {"bm25": 0.4, "semantico": 0.6},
        "resumen": resumen, "consultas": informe,
    }, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporal.replace(salida)
    print(f"Reporte guardado: {salida.name}")


if __name__ == "__main__":
    main()
