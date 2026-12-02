from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AsistenteChatRequest(BaseModel):
    model_config = ConfigDict(json_schema_extra={
        "examples": [{"pregunta": "¿Puedo anular el turno que aparté y qué pasa con el pago?", "historial": []}],
    })

    pregunta: str = Field(min_length=1, max_length=1000)
    historial: list[dict[str, str]] = Field(default_factory=list, max_length=12)


class FuenteAsistente(BaseModel):
    id: str
    seccion: str
    pagina: int
    titulo: str
    fragmento: str


class AsistenteChatResponse(BaseModel):
    respuesta: str
    sugerencias: list[str] = Field(default_factory=list)
    respaldo_local: bool = False
    modo: Literal["rag", "documental", "sin_evidencia"]
    fuentes: list[FuenteAsistente] = Field(default_factory=list)
