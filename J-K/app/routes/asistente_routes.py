from fastapi import APIRouter, Request

from app.schemas.asistente_schema import AsistenteChatRequest, AsistenteChatResponse
from app.services.asistente_service import responder
from app.utils.rate_limit import error_demasiados_intentos, ip_cliente

router = APIRouter(prefix="/asistente", tags=["Asistente"])


@router.post("/chat", response_model=AsistenteChatResponse)
def chat(data: AsistenteChatRequest, request: Request):
    respuesta = responder(data.pregunta, data.historial, f"ip:{ip_cliente(request)}")
    if respuesta is None:
        raise error_demasiados_intentos(
            "Has alcanzado el límite temporal de consultas. Intenta nuevamente en un momento."
        )
    return respuesta
