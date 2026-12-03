"""Valida la ontología con un razonador OWL (HermiT vía owlready2).

Guarda la evidencia en ``docs/evidencia/hermit.txt``. Si Java no está disponible,
se genera un aviso pero no se interrumpe el flujo de desarrollo.
"""

from pathlib import Path

try:
    from owlready2 import get_ontology, sync_reasoner
except Exception as exc:  # pragma: no cover - dependencia opcional en algunos entornos
    raise ImportError(
        "owlready2 no está instalado. Ejecuta: pip install owlready2"
    ) from exc

RUTA_OWL = Path(__file__).resolve().parent / "mantenimiento_web.owl"
EVIDENCIA = Path(__file__).resolve().parent.parent / "docs" / "evidencia" / "hermit.txt"


def validar() -> dict:
    onto = get_ontology(str(RUTA_OWL)).load()
    clases_antes = len(list(onto.classes()))
    individuos_antes = len(list(onto.individuals()))

    inconsistente = False
    error = None
    try:
        with onto:
            sync_reasoner()
    except Exception as exc:
        inconsistente = True
        error = str(exc)

    clases_despues = len(list(onto.classes()))
    individuos_despues = len(list(onto.individuals()))

    return {
        "ruta": RUTA_OWL.relative_to(RUTA_OWL.parent.parent).as_posix(),
        "inconsistente": inconsistente,
        "error": error,
        "clases_antes": clases_antes,
        "clases_despues": clases_despues,
        "individuos_antes": individuos_antes,
        "individuos_despues": individuos_despues,
    }


def main():
    resultado = validar()
    EVIDENCIA.parent.mkdir(parents=True, exist_ok=True)

    lineas = [
        "Validación de la ontología mantenimiento_web.owl",
        "==============================================",
        f"Ruta: {resultado['ruta']}",
        f"Inconsistencias detectadas: {1 if resultado['inconsistente'] else 0}",
    ]
    if resultado["error"]:
        lineas.append(f"Error / advertencia: {resultado['error']}")
    lineas.extend(
        [
            f"Clases declaradas: {resultado['clases_antes']}",
            f"Clases tras inferencia: {resultado['clases_despues']}",
            f"Individuos declarados: {resultado['individuos_antes']}",
            f"Individuos tras inferencia: {resultado['individuos_despues']}",
        ]
    )
    EVIDENCIA.write_text("\n".join(lineas) + "\n", encoding="utf-8")

    print("\n".join(lineas))
    return 1 if resultado["inconsistente"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
