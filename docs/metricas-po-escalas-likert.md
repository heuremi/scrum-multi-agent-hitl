# Conformidad del estudiante con la salida del PO-IA

Borrador del 2026-11-25. Se basa en los papers con etiqueta `remi_po` de Zotero (*multi-agent-sdlc*, grupo 6641575) y en Verwijs & Russo 2023.

**Objetivo.** Al cerrar dos fases del proyecto, cada estudiante evalúa qué tan conforme está con lo que propuso el PO-IA:

| Cuestionario | Fase | Qué propuso el PO-IA |
|---|---|---|
| 1 | Inicio del proyecto | preguntas, historias de usuario, criterios de aceptación y refinamientos |
| 2 | Sprint Planning | objetivo de sprint e historias candidatas |

**Formato de respuesta**
- Cada estudiante responde de forma individual; después se agrega por grupo.
- Anclas: 1 = muy en desacuerdo, 2 = en desacuerdo, 3 = ni de acuerdo ni en desacuerdo, 4 = de acuerdo, 5 = muy de acuerdo.
- Cada cuestionario termina con una pregunta abierta, como hace ALAS (p. 10).
- Instrucción para el estudiante: *"Responde pensando en lo que propuso el PO-IA, no en la versión final que quedó después de tus cambios."*

**Etiqueta de cada ítem**
- **[L] Literatura:** el ítem sale casi directo de un paper.
- **[A] Adaptación:** el ítem convierte en pregunta un criterio de un paper.
- **[P] Propuesta del equipo:** sin respaldo directo en los papers.

Todos los ítems están redactados por nosotras y ninguno está validado en nuestro contexto.

## Cuestionario 1. Inicio del proyecto

Se aplica al terminar de generar y revisar el backlog.

### Historias propuestas

| # | Ítem | Fuente | Tipo |
|---|---|---|---|
| I1 | Las historias que propuso el PO-IA eran fáciles de entender. | ALAS `IZCI5VHP` S1, p. 11 | L |
| I2 | Cada historia dejaba claro el rol, lo que necesita y para qué. | ALAS S4, p. 11; `YZEGRSSG` (V), p. 10 | L |
| I3 | Las historias tenían un tamaño adecuado para un sprint. | ALAS S2, p. 11; `YZEGRSSG` (S), p. 10 | A |
| I4 | Las historias describían necesidades, sin imponer cómo implementarlas. | `YZEGRSSG` (N), p. 10 | A |
| I5 | Las historias se podían desarrollar sin depender unas de otras. | `YZEGRSSG` (I), p. 10 | A |
| I6 | Mi equipo podría estimar el esfuerzo de las historias propuestas. | `YZEGRSSG` (E), p. 10 | A |
| I7 | Las historias eran técnicamente realizables por mi equipo. | ALAS S5, p. 11 | L |
| I8 | El PO-IA no agregó funcionalidades, tecnologías ni supuestos que no estuvieran en el contexto o en mis respuestas. | ALAS p. 13 (*scope creep*); `VEQZDSKG` pp. 12-14 (alucinaciones); `YZEGRSSG` pp. 14-15 | A |

### Criterios de aceptación

| # | Ítem | Fuente | Tipo |
|---|---|---|---|
| I9 | Los criterios de aceptación permitían verificar si cada historia está terminada. | ALAS S6 y S7, p. 11; `YZEGRSSG` (T), p. 10 | L |
| I10 | Los criterios eran claros y se podían interpretar de una sola forma. | `KAW6LERR` p. 7 (no ambigüedad) | A |
| I11 | Los criterios cubrían lo que yo esperaba de cada historia. | `KAW6LERR` p. 7 (completitud y correctitud); `VEQZDSKG` pp. 12-14 | A |

### Preguntas y refinamiento

| # | Ítem | Fuente | Tipo |
|---|---|---|---|
| I12 | Las preguntas del PO-IA eran necesarias para escribir las historias. | `KAW6LERR` p. 9 (EQR: preguntas que aclaran un requisito) | A |
| I13 | Las preguntas del PO-IA eran claras y fáciles de responder. | `analyze.md`; `KAW6LERR` no evalúa la claridad | P |
| I14 | Cuando pedí cambios, el PO-IA los incorporó sin cambiar la intención de la historia. | `YZEGRSSG` pp. 14-15 y 31 (preservar la intención) | A |

### Conformidad global

| # | Ítem | Fuente | Tipo |
|---|---|---|---|
| I15 | En general, estoy conforme con las historias que propuso el PO-IA. | ALAS, satisfacción global, Tabla 2, p. 12 | A |

**Pregunta abierta:** ¿Qué cambiarías de lo que propuso el PO-IA?

## Cuestionario 2. Sprint Planning

Se aplica al terminar el Sprint Planning.

| # | Ítem | Fuente | Tipo |
|---|---|---|---|
| S1 | El objetivo de sprint que propuso el PO-IA era claro. | Verwijs & Russo `8U6IB6P7`, Shared Goals, p. 47 | A |
| S2 | El objetivo describía un resultado valioso para los usuarios, no una lista de tareas. | `8U6IB6P7` Value Focus, p. 47; `propose_goal.md` | A |
| S3 | El objetivo era alcanzable con la capacidad de mi equipo. | `propose_goal.md` | P |
| S4 | Las historias candidatas que propuso el PO-IA servían al objetivo. | `propose_candidates.md` | P |
| S5 | Las historias candidatas respetaban la prioridad del backlog. | `8U6IB6P7` Value Focus, p. 47 (backlog ordenado con una estrategia) | A |
| S6 | La cantidad de historias candidatas le permitió a mi equipo elegir. | `propose_candidates.md` | P |
| S7 | Cuando di feedback, el PO-IA lo incorporó en su nueva propuesta. | `propose_goal.md` y `propose_candidates.md` | P |
| S8 | En general, estoy conforme con el objetivo y las historias que propuso el PO-IA. | ALAS, satisfacción global, Tabla 2, p. 12 | A |

**Pregunta abierta:** ¿Qué cambiarías del objetivo o de las historias candidatas?

## Qué respalda cada cuestionario en la literatura

- **Inicio del proyecto: buen respaldo.**
  - ALAS (`IZCI5VHP`) es el caso más parecido: 11 o 12 profesionales evaluaron con Likert de 1 a 5 las historias que mejoró un agente PO.
  - Hernández-Agüero (`YZEGRSSG`) aporta las definiciones INVEST.
  - Límite: ALAS no reporta concordancia ni validó su escala, y solo evaluó 2 historias.
- **Sprint Planning: respaldo débil.**
  - Ningún paper evalúa un agente PO en el planning.
  - Verwijs & Russo tiene escalas validadas, Shared Goals (α .924) y Value Focus (α .799), pero miden equipos humanos; su confiabilidad no se traslada.
  - Por eso casi todos los ítems de S son propuesta del equipo.

## Para el análisis

1. **Contrastar con lo observado.** La conformidad declarada se compara con lo que realmente hizo cada estudiante: la tasa de aprobación de historias y de refinamientos, que ya queda registrada en `Backlog.runs`. Una conformidad alta con muchos rechazos (o al revés) es un hallazgo en sí mismo.
2. **Piloto antes de la intervención.**
   - Calcular α u ω para el cuestionario 1 completo y para el bloque de historias (I1-I8).
   - Los bloques de 1 a 3 ítems no dan para calcular confiabilidad; esos se reportan ítem por ítem.
3. **Pendientes de verificación.**
   - Los atributos ISO 29148 de `story_rules.md` no están verificados contra la norma (afecta a I10 e I11 si se citan como ISO).
   - Las páginas de Verwijs & Russo corresponden al PDF de arXiv v3.
   - No se verificó la redacción exacta del ítem de satisfacción de ALAS.
4. **Evaluación opcional por expertos.** Si además quieren que expertos evalúen cada historia, la rúbrica INVEST de 1 a 5 de Hernández-Agüero se puede usar tal cual:
   - Anclas: de "no cumple" a "cumple totalmente" (p. 12).
   - Definiciones en la p. 10.
   - Concordancia con ICC y α de Krippendorff (pp. 28-29).

## Referencias (Zotero, grupo multi-agent-sdlc)

- Chen, M., Zhong, Z., Wang, M., Liang, L., Chen, R., & He, P. (2026). Don't Guess, Just Ask: Evaluating Interactive Requirement Clarification for Repository-Level Software Development. arXiv:2610.13022. `KAW6LERR`
- Hernández-Agüero, E., Quesada-López, C., & Chaves-Sánchez, J. P. (2027). Assessing and refining user stories using large language models: a replication study in a real-world organizational software-development setting. *Science of Computer Programming*, 257, 103575. `YZEGRSSG`
- Sami, M. A., Waseem, M., Zhang, Z., Rasheed, Z., Systä, K., & Abrahamsson, P. (2024). AI based Multiagent Approach for Requirements Elicitation and Analysis. arXiv:2409.00038. `VEQZDSKG`
- Verwijs, C., & Russo, D. (2023). A Theory of Scrum Team Effectiveness. *ACM TOSEM*, 32(3). `8U6IB6P7`
- Zhang, Z., Rayhan, M., Herda, T., Goisauf, M., & Abrahamsson, P. (2024). LLM-based agents for automating the enhancement of user story quality: An early report. arXiv:2403.09442. `IZCI5VHP`

Revisados sin ítems aprovechables para conformidad: iReDev (`2AAKVIZL`), TraceDev (`SK4CMJVR`), Agile V (`DNSYUIF6`), Bandi & Demir SLR (`636SNT2X`), CogniSim (`IC8Q98YN`) y Sami et al. 2024b (`GKIYWRZN`).
