"""Carga documentos y prepara fragmentos para ambos recuperadores."""

from hashlib import sha256
from pathlib import Path
import re

import tiktoken
from langchain_community.document_loaders import TextLoader
from langchain_core.documents import Document
from langchain_text_splitters import (
    MarkdownHeaderTextSplitter,
    RecursiveCharacterTextSplitter,
)

DATA_DIR = Path(__file__).resolve().parent / "data"
CHUNK_SIZE = 700
CHUNK_OVERLAP = 100
CATEGORIAS = {
    "archivos.md": "archivos",
    "json.md": "serializacion",
    "excepciones.md": "errores",
    "fechas.md": "fechas",
    "logging.md": "observabilidad",
}


def preparar_documentos() -> list[Document]:
    tokenizer = tiktoken.get_encoding("cl100k_base")
    por_titulos = MarkdownHeaderTextSplitter(
        headers_to_split_on=[("#", "titulo"), ("##", "seccion"), ("###", "subseccion")],
        strip_headers=False,
    )
    por_tamano = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        length_function=lambda texto: len(tokenizer.encode_ordinary(texto)),
        separators=["\n\n", "\n", ". ", " ", ""],
    )

    fragmentos = []
    for archivo in sorted(DATA_DIR.glob("*.md")):
        documento = TextLoader(str(archivo), encoding="utf-8").load()[0]
        texto = documento.page_content
        primera_linea = texto.splitlines()[0] if texto else ""
        url = primera_linea.removeprefix("Fuente oficial: ").strip()
        if not primera_linea.startswith("Fuente oficial: https://"):
            raise ValueError(f"Falta identificar la fuente oficial en {archivo.name}")

        # La cabecera de procedencia se conserva como metadato, fuera del contenido.
        _, separador, contenido = texto.partition("\n\n")
        if not separador or not contenido.strip():
            raise ValueError(f"El documento {archivo.name} está vacío.")
        primer_titulo = re.search(r"^#{1,6} ", contenido, flags=re.MULTILINE)
        if primer_titulo is None:
            raise ValueError(f"Faltan títulos Markdown en {archivo.name}")
        contenido = contenido[primer_titulo.start():]
        secciones = por_titulos.split_text(contenido)
        for seccion in secciones:
            seccion.metadata.update({
                "source": archivo.name,
                "source_url": url,
                "category": CATEGORIAS.get(archivo.name, "general"),
                # Markdown no tiene páginas físicas. 0 representa 'no aplica'.
                "page": 0,
            })

        for fragmento in por_tamano.split_documents(secciones):
            if not fragmento.page_content.strip():
                continue
            identidad = (
                archivo.name + "\n"
                + str(sorted(fragmento.metadata.items())) + "\n"
                + fragmento.page_content
            )
            fragmento.metadata["chunk_id"] = sha256(identidad.encode("utf-8")).hexdigest()
            fragmento.metadata["token_count"] = len(
                tokenizer.encode_ordinary(fragmento.page_content)
            )
            fragmentos.append(fragmento)

    if not fragmentos:
        raise ValueError("No se encontraron documentos Markdown en data.")
    ids = [fragmento.metadata["chunk_id"] for fragmento in fragmentos]
    if len(ids) != len(set(ids)):
        raise ValueError("Hay fragmentos duplicados con la misma identidad.")
    return fragmentos


if __name__ == "__main__":
    fragmentos = preparar_documentos()
    print(f"Tamaño máximo: {CHUNK_SIZE} tokens. Overlap objetivo: {CHUNK_OVERLAP}.")
    print("Los cortes priorizan títulos y párrafos; el solapamiento puede ser menor.")
    print("Página 0 significa que el documento Markdown no tiene página física.")
    for archivo in sorted({f.metadata["source"] for f in fragmentos}):
        grupo = [f for f in fragmentos if f.metadata["source"] == archivo]
        print(f"\n{archivo}: {len(grupo)} fragmentos")
        for numero, fragmento in enumerate(grupo, start=1):
            titulos = [fragmento.metadata[k] for k in ("titulo", "seccion", "subseccion")
                       if k in fragmento.metadata]
            print(f"  {numero}. {fragmento.metadata['token_count']} tokens | {' > '.join(titulos)}")
    print(f"\nTotal: {len(fragmentos)} fragmentos disponibles para recuperar top-5.")
