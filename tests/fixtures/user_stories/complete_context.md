# Reserva de Salas: documento de visión

## Visión
Que los profesores de la Facultad de Ingeniería puedan encontrar y reservar una sala disponible por sí mismos, sin depender de intercambios de correo con la secretaría.

## Problema actual
Hoy los profesores piden salas escribiendo un correo a la secretaría de la facultad. La secretaría revisa una planilla compartida, responde si la sala está libre y anota la reserva a mano.

Esto genera tres problemas frecuentes:
- **Dobles reservas:** dos profesores reciben confirmación para la misma sala y el mismo horario.
- **Demoras:** las respuestas pueden tardar uno o dos días, sobre todo al inicio del semestre.
- **Falta de visibilidad:** los profesores no saben qué salas están libres antes de preguntar.

## Usuarios
- **Profesores:** reservan salas para clases, ayudantías, evaluaciones y reuniones.
- **Secretaría de la facultad:** registra y desactiva salas, aprueba o rechaza las solicitudes de salas especiales y puede anular cualquier reserva indicando el motivo. Cuando anula una reserva, el profesor afectado recibe un aviso con ese motivo. También mantiene la lista de profesores habilitados para reservar y registra las fechas de inicio y fin de cada semestre. La secretaría no reserva salas a nombre de los profesores.

## Objetivos
1. Eliminar las dobles reservas.
2. Que un profesor pueda saber en el momento si una sala está disponible.
3. Reducir la carga de trabajo de la secretaría en la gestión de reservas.

## Funcionamiento esperado
- El profesor consulta la disponibilidad de las salas por fecha y horario.
- El profesor reserva una sala disponible indicando el motivo de uso, que puede ser: clase, ayudantía, evaluación o reunión. El motivo es informativo y no cambia las reglas de la reserva.
- Una reserva dura como máximo 4 horas. No hay límite de reservas ni de horas por profesor.
- Solo se puede reservar dentro del semestre en curso, hasta su fecha de término.
- Una reserva se debe hacer con al menos 24 horas de anticipación. Se puede cancelar hasta 2 horas antes de su inicio; después de ese plazo, solo la secretaría puede anularla.
- Las salas especiales son los laboratorios de computación y el auditorio. Sus reservas quedan en estado "pendiente" hasta que la secretaría las aprueba o las rechaza. El profesor recibe un aviso con la decisión.
- El profesor puede crear una reserva recurrente: la misma sala, el mismo día y el mismo horario, todas las semanas hasta el fin del semestre. Si alguna de esas semanas la sala ya está ocupada, se le informa qué fechas no se pudieron reservar y el resto se reserva igual.
- El profesor puede ver y cancelar sus propias reservas.

## Alcance
- Incluye las salas de clases y salas de reuniones de la Facultad de Ingeniería, además de los laboratorios de computación y el auditorio.
- La integración con el sistema de horarios académicos de la universidad queda fuera de esta versión.
- No incluye la reserva de equipamiento (proyectores, notebooks, etc.).
- No incluye salas de otras facultades.

## Restricciones
- Solo pueden reservar los profesores que están en la lista de profesores habilitados de la facultad. Si un profesor sale de la lista, sus reservas futuras se anulan.
- Una sala no puede tener dos reservas que se superpongan en horario.
