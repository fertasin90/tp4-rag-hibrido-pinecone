import os
from pathlib import Path

from dotenv import load_dotenv


def main() -> None:
    archivo_env = Path(__file__).resolve().parent / ".env"
    load_dotenv(archivo_env)
    requeridas = ("PINECONE_API_KEY", "OPENAI_API_KEY", "INDEX_NAME")
    faltantes = [nombre for nombre in requeridas if not os.getenv(nombre, "").strip()]
    if faltantes:
        raise SystemExit("Falta completar la configuración: " + ", ".join(faltantes))
    print("Configuración presente. Las claves no se muestran.")
    print("Esta comprobación es local. La conexión se verificará al crear el índice.")


if __name__ == "__main__":
    main()
