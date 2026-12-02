import json
from unittest import TestCase
from unittest.mock import Mock, patch

import requests

from app.services.asistente_service import responder


class AsistenteTest(TestCase):
    def test_recupera_la_cancelacion_y_no_la_creacion_de_una_reserva(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            resultado = responder(
                "¿Puedo anular el turno que aparté y qué pasa con el pago?", [], self.id(),
            )

        self.assertEqual(resultado.modo, "documental")
        self.assertEqual(resultado.fuentes[0].id, "cancelar-reserva")
        self.assertEqual(resultado.fuentes[0].pagina, 16)
        self.assertIn("el importe se revierte", resultado.respuesta)

    def test_recupera_el_tema_de_una_pregunta_de_seguimiento(self):
        historial = [{"role": "user", "content": "¿Cómo cancelo una reserva?"}]
        with patch.dict("os.environ", {"OPENAI_API_KEY": ""}):
            resultado = responder("¿Y qué pasa con el pago?", historial, self.id())

        self.assertEqual(resultado.fuentes[0].id, "cancelar-reserva")

    def test_sin_evidencia_no_llama_al_modelo(self):
        with patch("app.services.asistente_service.requests.post") as post:
            resultado = responder("¿Cuánto cuesta la suscripción premium de EV Charge?", [], self.id())

        self.assertEqual(resultado.modo, "sin_evidencia")
        self.assertEqual(resultado.fuentes, [])
        post.assert_not_called()

    def test_envia_fragmentos_recuperados_y_cita_fuentes_validas(self):
        proveedor = Mock()
        contenido = {"respuesta": "Abre el panel y selecciona Cancelar.", "fuentes": ["cancelar-reserva"]}
        proveedor.json.return_value = {"choices": [{"message": {"content": json.dumps(contenido)}}]}

        with patch.dict("os.environ", {"OPENAI_API_KEY": "clave-de-prueba"}):
            with patch("app.services.asistente_service.requests.post", return_value=proveedor) as post:
                resultado = responder("¿Cómo cancelo una reserva?", [], self.id())

        self.assertEqual(resultado.modo, "rag")
        self.assertEqual(resultado.fuentes[0].id, "cancelar-reserva")
        contexto = post.call_args.kwargs["json"]["messages"][-1]["content"]
        self.assertIn("cancelar-reserva", contexto)
        self.assertNotIn("comprar-productos", contexto)

    def test_descarta_citas_del_modelo_que_no_se_recuperaron(self):
        proveedor = Mock()
        contenido = {"respuesta": "Afirmación sin respaldo", "fuentes": ["comprar-productos"]}
        proveedor.json.return_value = {"choices": [{"message": {"content": json.dumps(contenido)}}]}

        with patch.dict("os.environ", {"OPENAI_API_KEY": "clave-de-prueba"}):
            with patch("app.services.asistente_service.requests.post", return_value=proveedor):
                resultado = responder("¿Cómo cancelo una reserva?", [], self.id())

        self.assertTrue(resultado.respaldo_local)
        self.assertEqual(resultado.fuentes[0].id, "cancelar-reserva")

    def test_mantiene_la_fuente_si_el_proveedor_no_responde(self):
        with patch.dict("os.environ", {"OPENAI_API_KEY": "clave-de-prueba"}):
            with patch("app.services.asistente_service.requests.post", side_effect=requests.Timeout):
                resultado = responder("¿Cómo cancelo una reserva?", [], self.id())

        self.assertEqual(resultado.modo, "documental")
        self.assertEqual(resultado.fuentes[0].id, "cancelar-reserva")
