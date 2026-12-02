import json
import re
import unicodedata
from collections import Counter
from functools import lru_cache
from math import log, sqrt
from pathlib import Path

from app.schemas.asistente_schema import FuenteAsistente


_MANUAL = Path(__file__).resolve().parents[1] / "data" / "manual_asistente.json"
_COMUNES = set(
    "a al ahi algo asi como con cual cuales cuando cuanta cuanto de del desde donde el ella en es esa "
    "ese eso esta este esto hay la las le lo los me mi mis mucha necesito no o para pasa puede puedo "
    "por porque que quiero se si sin sobre su sus te tengo tu tus un una y ya ev charge app donde "
    "abre selecciona toca panel cuenta consulta consultar aparece ver revisar luego despues".split()
)
_VARIANTES = {
    "cancelar": "anular cancelo anulo cancelada cancelado cancelacion deshacer desistir",
    "reserva": "reservar reservas reserve reservada turno turnos cita citas apartar aparte apartado agendar agende",
    "reembolso": "reembolsan reembolsar reintegro devuelve devuelven devuelvan devolucion devolver revierte reverso",
    "pago": "pagar pagos pague pagado",
    "vehiculo": "carro carros auto coche vehiculos",
    "estacion": "estaciones electrolinera electrolineras",
    "cargador": "cargadores",
    "conector": "conectores enchufe enchufes toma tomas",
    "compatible": "compatibilidad compatibles sirve sirven",
    "disponible": "disponibilidad libres libre disponibles",
    "horario": "horarios hora horas franja franjas",
    "editar": "reprogramar reprogramo modifico modificar cambio cambiar aplazar mover reagendar",
    "agregar": "agrego agregue registrar registro registrarlo anadir anado",
    "costo": "costos valor precio precios cuesta costaria tarifa tarifas cotizacion cotizar",
    "contrasena": "contrasenas clave claves",
    "notificacion": "notificaciones avisos campana",
    "favorito": "favoritos",
    "reportar": "reporte reportes reporto informar denunciar",
    "falla": "fallas averia averias roto rota danado danada danos",
    "hacer": "hago",
}
_SINONIMOS = {
    variante: termino
    for termino, variantes in _VARIANTES.items()
    for variante in variantes.split()
}
_SEGUIMIENTO = re.compile(r"^(?:y\b|eso\b|en ese caso\b|entonces\b)")


def _normalizar(texto: str) -> str:
    return "".join(
        letra for letra in unicodedata.normalize("NFD", texto.casefold())
        if not unicodedata.combining(letra)
    )


def _terminos(texto: str) -> list[str]:
    return [
        _SINONIMOS.get(termino, termino)
        for termino in re.findall(r"[a-z0-9]+", _normalizar(texto))
        if termino not in _COMUNES and len(termino) > 1
    ]


def _vector(terminos: list[str], pesos: dict[str, float]) -> dict[str, float]:
    vector = {
        termino: (1 + log(frecuencia)) * pesos.get(termino, 1.0)
        for termino, frecuencia in Counter(terminos).items()
    }
    norma = sqrt(sum(valor * valor for valor in vector.values()))
    return {termino: valor / norma for termino, valor in vector.items()}


@lru_cache(maxsize=1)
def _indice() -> tuple[list[tuple[FuenteAsistente, dict[str, float], list[str]]], dict[str, float]]:
    """Carga el manual e indexa sus fragmentos una vez por proceso."""
    entradas = json.loads(_MANUAL.read_text(encoding="utf-8"))
    fuentes = [FuenteAsistente.model_validate(entrada) for entrada in entradas]
    # El título y las consultas de ejemplo ayudan a distinguir procedimientos parecidos.
    documentos = [
        _terminos(fuente.titulo) * 2 + _terminos(entrada["consultas"]) * 2 + _terminos(fuente.fragmento)
        for fuente, entrada in zip(fuentes, entradas)
    ]
    frecuencias = Counter(termino for terminos in documentos for termino in set(terminos))
    pesos = {
        termino: 1 + log((1 + len(documentos)) / (1 + frecuencia))
        for termino, frecuencia in frecuencias.items()
    }
    documentos_indexados = [
        (fuente, _vector(terminos, pesos), [_normalizar(frase) for frase in entrada.get("frases", [])])
        for fuente, terminos, entrada in zip(fuentes, documentos, entradas)
    ]
    return documentos_indexados, pesos


def recuperar(pregunta: str, historial: list[dict[str, str]]) -> list[FuenteAsistente]:
    """Recupera hasta tres fragmentos según similitud coseno de vectores TF-IDF."""
    indice, pesos = _indice()
    texto = _normalizar(pregunta).lstrip(" ¿?")
    terminos = _terminos(texto)
    # En un seguimiento breve, la pregunta anterior aporta el tema al que se refiere el usuario.
    if _SEGUIMIENTO.match(texto) and len(terminos) <= 3 and all(t in pesos for t in terminos):
        anterior = next(
            (item["content"] for item in reversed(historial) if item["role"] == "user"),
            "",
        )
        terminos += _terminos(anterior)

    unicos = set(terminos)
    if not unicos or len(unicos.intersection(pesos)) * 2 < len(unicos):
        return []

    # Con vectores normalizados, el producto escalar equivale a la similitud coseno.
    consulta = _vector(terminos, pesos)
    resultados = [
        (sum(valor * documento.get(termino, 0) for termino, valor in consulta.items())
         + (0.28 if any(frase in texto for frase in frases) else 0), fuente)
        for fuente, documento, frases in indice
    ]
    resultados.sort(key=lambda resultado: resultado[0], reverse=True)
    if not resultados:
        return []
    # Exige relevancia mínima y conserva los fragmentos cuyo puntaje se acerca al mejor.
    umbral = max(0.22, resultados[0][0] * 0.75)
    return [fuente for similitud, fuente in resultados[:3] if similitud >= umbral]
