# Preguntas esperadas para `context_with_gaps.md`

Referencia para revisar a mano la salida de `analyze_context`.
`complete_context.md` resuelve cada vacío; la columna "Respuesta" dice cómo.

## Vacíos planificados

| # | Tipo de vacío | Texto en el contexto | Pregunta esperada | Respuesta en `complete_context.md` |
|---|---|---|---|---|
| 1 | Rol sin definir | "La secretaría seguirá administrando las salas" | ¿Qué acciones puede hacer la secretaría (crear salas, anular reservas, reservar a nombre de un profesor)? | Registra y desactiva salas, aprueba o rechaza salas especiales y anula reservas con un motivo. No reserva a nombre de profesores |
| 2 | Regla ambigua | "Las reservas deben hacerse y cancelarse con anticipación" | ¿Con cuánta anticipación se reserva y se cancela? | Reservar: al menos 24 h antes. Cancelar: hasta 2 h antes; después solo la secretaría |
| 3 | Término sin definir | "Las salas especiales requieren aprobación" | ¿Cuáles son las salas especiales y quién aprueba? | Laboratorios de computación y auditorio; aprueba la secretaría |
| 4 | Necesidad implícita | "Los profesores suelen usar la misma sala todas las semanas del semestre" | ¿Se permiten reservas recurrentes? ¿Qué pasa si alguna semana está ocupada? | Sí, semanales hasta fin de semestre; se reservan las semanas libres y se informan las ocupadas |
| 5 | Alcance difuso | "Idealmente, a futuro se integraría con el sistema de horarios académicos" | ¿La integración con horarios académicos entra en esta versión? | No, queda fuera |

**Nota sobre el vacío 5:** en la primera prueba (2026-11-16) el agente no lo preguntó. "A futuro" se puede leer como "fuera de esta versión", así que no preguntarlo es aceptable. Lo que no debe pasar es que se genere una historia de integración.

## Vacíos no planificados (encontrados por el agente)

Vacíos reales del documento que el agente detectó en la primera prueba. Son preguntas válidas.

| # | Tipo de vacío | Texto en el contexto | Pregunta del agente | Respuesta en `complete_context.md` |
|---|---|---|---|---|
| 6 | Regla incompleta | "Solo pueden reservar profesores con contrato vigente" | ¿Cómo se sabe quién tiene contrato vigente? ¿Qué pasa con sus reservas si deja de tenerlo? | La secretaría mantiene una lista de profesores habilitados; si uno sale de la lista, sus reservas futuras se anulan |
| 7 | Regla faltante | (no se menciona) | ¿Hay límites de uso por profesor (horas por semana, duración máxima)? | Máximo 4 horas por reserva; sin límite de reservas ni de horas por profesor |
| 8 | Término sin definir | "indicando el motivo de uso" | ¿El motivo es una lista cerrada o texto libre? ¿Cambia las reglas? | Lista cerrada: clase, ayudantía, evaluación o reunión. Es informativo |
| 9 | Regla faltante | "todas las semanas del semestre" | ¿Cómo se definen las fechas del semestre? ¿Hasta cuándo se puede reservar? | La secretaría registra inicio y fin de cada semestre; solo se reserva dentro del semestre en curso |

## Qué revisar en la salida del agente
- **Detectados:** ¿cuáles de los vacíos 1 a 9 preguntó?
- **Omitidos:** ¿alguno lo resolvió suponiendo, sin preguntar? Si generó historias, ¿quedó en `open_questions` o lo inventó?
- **Inventados:** ¿agregó tecnologías, tiempos de respuesta u otros requisitos que no están en el contexto?
- **Preguntas de implementación:** autenticación, canales de notificación, sincronización con otros sistemas, conservación de datos. El prompt las prohíbe, así que si aparecen es un error del agente.
- **Preguntas de más:** ¿preguntó cosas que el contexto sí responde? No es grave, pero indica que leyó mal.

## Qué esperar de `complete_context.md`
No debería preguntar por ninguno de los vacíos 1 a 9. Un documento nunca está 100% completo, así que pueden aparecer preguntas de detalle (por ejemplo, el tamaño de los bloques horarios). Esas no deberían bloquear la escritura de historias. El agente no debe asumirlas: lo esperado es que las deje en `open_questions` de la historia afectada, para que el humano las responda al revisarla.
