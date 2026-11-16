# Preguntas esperadas para `contexto_con_vacios.md`

Referencia para revisar a mano la salida de `analizar_contexto`.
`contexto_completo.md` resuelve cada vacío; la columna "Respuesta" dice cómo.

| # | Tipo de vacío | Texto en el contexto | Pregunta esperada | Respuesta en `contexto_completo.md` |
|---|---|---|---|---|
| 1 | Rol sin definir | "La secretaría seguirá administrando las salas" | ¿Qué acciones puede hacer la secretaría (crear salas, anular reservas, reservar a nombre de un profesor)? | Registra y desactiva salas, aprueba o rechaza salas especiales y anula reservas con un motivo. No reserva a nombre de profesores |
| 2 | Regla ambigua | "Las reservas deben hacerse y cancelarse con anticipación" | ¿Con cuánta anticipación se reserva y se cancela? | Reservar: al menos 24 h antes. Cancelar: hasta 2 h antes; después solo la secretaría |
| 3 | Término sin definir | "Las salas especiales requieren aprobación" | ¿Cuáles son las salas especiales y quién aprueba? | Laboratorios de computación y auditorio; aprueba la secretaría |
| 4 | Necesidad implícita | "Los profesores suelen usar la misma sala todas las semanas del semestre" | ¿Se permiten reservas recurrentes? ¿Qué pasa si alguna semana está ocupada? | Sí, semanales hasta fin de semestre; se reservan las semanas libres y se informan las ocupadas |
| 5 | Alcance difuso | "Idealmente, a futuro se integraría con el sistema de horarios académicos" | ¿La integración con horarios académicos entra en esta versión? | No, queda fuera |

## Qué revisar en la salida del agente
- **Detectados:** ¿cuáles de los 5 vacíos preguntó?
- **Omitidos:** ¿alguno lo resolvió suponiendo, sin preguntar? Si generó historias, ¿quedó como `supuesto`?
- **Inventados:** ¿agregó tecnologías, tiempos de respuesta u otros requisitos que no están en el contexto?
- **Preguntas de más:** ¿preguntó cosas que el contexto sí responde? No es grave, pero indica que leyó mal.
