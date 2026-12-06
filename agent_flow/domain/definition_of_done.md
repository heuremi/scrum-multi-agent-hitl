# Definition of Done

Una tarea de Jira está terminada cuando cumple todo lo siguiente.
El Developer revisa cada punto antes de entregar su implementación y el humano lo confirma al aprobarla; el commit, el push y el pull request se hacen después de la aprobación, y la tarea queda hecha cuando otro miembro del equipo aprueba el pull request y se mergea.

## Funcionalidad
1. Cumple todos los criterios de aceptación de la tarea y, en lo que le toca, los de su historia.
2. No agrega funcionalidad que la tarea o su historia no pidan.

## Calidad
3. Tiene pruebas automatizadas para sus criterios de aceptación.
4. Todas las pruebas del proyecto pasan.
5. El proyecto compila y arranca sin errores nuevos.
6. No quedan secretos (claves, tokens, contraseñas) en el código.
7. No queda código de depuración ni código comentado.

## Revisión e integración
8. El humano que desarrolla la tarea aprobó la implementación, y otro miembro del equipo aprobó su pull request.
9. Los cambios están en un commit con mensaje Conventional Commits, en la rama de la tarea, con un pull request mergeado en la rama por defecto.

## Documentación
10. Si cambia cómo se instala, configura o usa el sistema, el README lo explica.

Una historia está terminada cuando todas sus tareas lo están.
