import { api } from './httpClient';

export type MensajeAsistente = { role: 'user' | 'assistant'; content: string };
export type FuenteAsistente = {
  id: string;
  seccion: string;
  pagina: number;
  titulo: string;
  fragmento: string;
};

export type RespuestaAsistente = {
  respuesta: string;
  sugerencias: string[];
  respaldo_local: boolean;
  modo: 'rag' | 'documental' | 'sin_evidencia';
  fuentes: FuenteAsistente[];
};

export type MensajeChat = MensajeAsistente & { evidencia?: Pick<RespuestaAsistente, 'modo' | 'fuentes'> };

export async function preguntarAsistente(pregunta: string, historial: MensajeAsistente[]) {
  const { data } = await api.post<RespuestaAsistente>('/asistente/chat', {
    pregunta,
    historial: historial.map(({ role, content }) => ({ role, content })),
  });
  return data;
}
