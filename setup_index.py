import os
from time import monotonic, sleep

from pinecone import Pinecone, ServerlessSpec

from verificar_configuracion import main as verificar_configuracion

DIMENSION = 1536
METRIC = "cosine"
CLOUD = "aws"
REGION = "us-east-1"


def preparar_indice(cliente: Pinecone, nombre: str) -> None:
    if nombre not in cliente.list_indexes().names():
        print(f"Creando índice {nombre} en {CLOUD}/{REGION}...", flush=True)
        cliente.create_index(
            name=nombre,
            dimension=DIMENSION,
            metric=METRIC,
            spec=ServerlessSpec(cloud=CLOUD, region=REGION),
            timeout=120,
        )
    else:
        print(f"El índice {nombre} ya existe. Verificando compatibilidad...", flush=True)

    limite = monotonic() + 120
    descripcion = cliente.describe_index(nombre)
    while not descripcion.status["ready"]:
        if monotonic() >= limite:
            raise TimeoutError("El índice todavía no está listo. Volvé a ejecutar el script.")
        sleep(2)
        descripcion = cliente.describe_index(nombre)

    if descripcion.dimension != DIMENSION or descripcion.metric != METRIC:
        raise ValueError("El índice existente necesita dimensión 1536 y métrica cosine.")
    if not descripcion.to_dict()["spec"].get("serverless"):
        raise ValueError("La consigna requiere un índice Serverless.")

    print(f"Índice listo: {nombre}")
    print(f"Dimensión: {DIMENSION} | Métrica: {METRIC} | Tipo: Serverless")
    print("Ya podemos continuar con la preparación y carga de documentos.")


if __name__ == "__main__":
    verificar_configuracion()
    cliente = Pinecone(api_key=os.environ["PINECONE_API_KEY"])
    preparar_indice(cliente, os.environ["INDEX_NAME"].strip())
