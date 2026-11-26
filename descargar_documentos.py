"""Descarga secciones de la documentación oficial de Python como Markdown."""

from html.parser import HTMLParser
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
FUENTES = [
    ("archivos.md", "tutorial/inputoutput.html", "reading-and-writing-files"),
    ("json.md", "library/json.html", "basic-usage"),
    ("excepciones.md", "tutorial/errors.html", "handling-exceptions"),
    ("fechas.md", "library/datetime.html", "strftime-and-strptime-behavior"),
    ("logging.md", "howto/logging.html", "basic-logging-tutorial"),
]


class SeccionMarkdown(HTMLParser):
    def __init__(self, seccion: str):
        super().__init__()
        self.seccion = seccion
        self.profundidad = 0
        self.partes = []

    def handle_starttag(self, tag, attrs):
        if tag == "section":
            if self.profundidad or dict(attrs).get("id") == self.seccion:
                self.profundidad += 1
        if not self.profundidad:
            return
        if tag in {"h1", "h2", "h3", "h4", "h5", "h6"}:
            self.partes.append("\n\n" + "#" * int(tag[1]) + " ")
        elif tag == "pre":
            self.partes.append("\n\n```text\n")
        elif tag in {"p", "dt", "tr"}:
            self.partes.append("\n\n")
        elif tag == "li":
            self.partes.append("\n- ")
        elif tag in {"td", "th"}:
            self.partes.append(" | ")

    def handle_endtag(self, tag):
        if self.profundidad and tag == "pre":
            self.partes.append("\n```\n")
        if tag == "section" and self.profundidad:
            self.profundidad -= 1

    def handle_data(self, data):
        if self.profundidad:
            self.partes.append(data.replace("¶", ""))


def main() -> None:
    destino = ROOT / "data"
    destino.mkdir(exist_ok=True)
    for nombre, pagina, seccion in FUENTES:
        url = f"https://docs.python.org/3.12/{pagina}"
        with urlopen(url, timeout=30) as respuesta:
            html = respuesta.read().decode("utf-8")
        parser = SeccionMarkdown(seccion)
        parser.feed(html)
        contenido = "".join(parser.partes).strip()
        if not contenido:
            raise ValueError(f"No se encontró la sección {seccion} en {url}")
        cabecera = (
            f"Fuente oficial: {url}#{seccion}\n\n"
            "Python 3.12 — documentación en inglés.\n"
            "Extracción de una sección con formato adaptado a Markdown.\n\n"
        )
        (destino / nombre).write_text(cabecera + contenido + "\n", encoding="utf-8")
        print(f"Guardado: data/{nombre} ({len(contenido)} caracteres)")


if __name__ == "__main__":
    main()
