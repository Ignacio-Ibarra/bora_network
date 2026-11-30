# bora_network: la lógica

Este documento explica **qué se quiere construir y por qué de esta manera**. Todavía no hay código.

## Objetivo

Dada una persona o una sociedad, traer la **red** a la que pertenece: con qué sociedades y con qué
personas está conectada a través de los avisos del Boletín Oficial.

`bora_network` no consulta el BORA directamente. Usa
[`bora_historia`](https://github.com/Ignacio-Ibarra/bora_historia) como cliente del timeline
(<https://timeline.boletinoficial.gob.ar/>) y construye la red encima.

### Dependencia de `bora_historia`

`bora_historia` es un repo público en GitHub y se trae con `uv` como dependencia descargable, no
como copia local ni como ruta relativa:

```
uv add "bora-historia @ git+https://github.com/Ignacio-Ibarra/bora_historia"
```

Eso la declara en `pyproject.toml` y fija el commit en `uv.lock`. Para actualizarla a lo último de
`main`: `uv lock --upgrade-package bora-historia`.

Esto mantiene a los dos paquetes independientes: `bora_network` solo usa la API pública de
`bora_historia` (`TimelineClient` y sus modelos) y no depende de dónde esté clonado el otro repo.

## Principio de diseño

Igual que en `bora_historia`: el paquete entrega **hechos, no decisiones**. Dice quién figura en qué
aviso y con qué rol, y deja que quien lo usa decida qué significa. No dice "estas dos sociedades son
del mismo grupo": dice cuántos vínculos las unen y en qué avisos están.

El análisis (centralidad, comunidades, detección de grupos) queda fuera del paquete. Se hace sobre la
red exportada, por ejemplo con `networkx`, que será una dependencia opcional.

## Qué se puede preguntar al timeline

El timeline no devuelve redes. Solo contesta preguntas puntuales:

| Pregunta | Método de `bora_historia` | Devuelve |
|---|---|---|
| ¿Qué avisos tiene esta sociedad? | `buscar_por_cuit` / `buscar_sociedad` | La sociedad y sus avisos, con `tags` por aviso |
| ¿En qué sociedades figura esta persona? | `buscar_persona` (por DNI o CUIT) | Lista de sociedades |

Cada aviso trae `tags` con datos extraídos: `dni`, `cuit`, `integrante`, `autoridad_designada`,
`integrante_renunciante`, `firmante`, entre otros. De ahí salen las personas.

## La idea: un grafo bipartito explorado por capas

Hay dos tipos de nodos, **sociedades** y **personas**, y los vínculos siempre van de un tipo al otro
(una persona figura en una sociedad). No hay vínculos persona-persona ni sociedad-sociedad directos:
dos sociedades están conectadas si comparten al menos una persona, y dos personas si comparten al
menos una sociedad.

La red se arma preguntando de forma repetida, una capa por vez (búsqueda en anchura):

1. **Semilla.** Una sociedad (por CUIT o nombre) o una persona (por DNI o CUIT).
2. **Sociedad → personas.** Se leen los `tags` de los avisos de la sociedad. Cada DNI o CUIT es una
   persona.
3. **Persona → sociedades.** Se consulta `buscar_persona`. Cada sociedad devuelta es un nodo nuevo.
4. Se repite el paso 2 y el 3 hasta la **profundidad** pedida, sin volver a visitar nodos ya vistos.

Profundidad 1 desde una sociedad son sus personas. Profundidad 2 son las otras sociedades de esas
personas. Cada capa extra multiplica las consultas, por eso la profundidad se acota.

### Ejemplo observado

Para la sociedad PIZZA DEL SUR S.R.L. (CUIT 30715268546), el aviso de constitución trae tres DNI. Al
buscar cada uno aparecieron 27, 14 y 7 sociedades. KEMEN GASTRONOMIA, BENTEKE y la propia PIZZA DEL SUR
estaban en los tres resultados: son sociedades con los mismos socios.

## Objetos

| Objeto | Qué es |
|---|---|
| `NodoId` | Identidad de un nodo: `("persona", dni_o_cuit)` o `("sociedad", cuit_o_razon_social)`. Hashable. |
| `Persona` | Identificador y los nombres con que aparece. |
| `Sociedad` | La de `bora_historia`, sin cambios. |
| `Vinculo` | Arista persona↔sociedad: `rol`, `id_aviso` (la evidencia) y `fecha`. |
| `Red` | Nodos y vínculos. `vecinos()`, `subred()` y exportación (`a_networkx()`). |
| `Explorador` | El recorrido por capas, con sus límites y reglas de poda. |
| `CacheConsultas` | Cache en disco de las respuestas, para no repetir consultas. |

El `Vinculo` guarda **qué aviso** lo respalda. Así cualquier conexión se puede explicar y verificar, y
se puede filtrar por fecha (la red "al día D").

## Reglas de exploración

- **Roles que crean vínculo:** `integrante`, `autoridad_designada` e `integrante_renunciante`.
- **`firmante` no crea vínculo ni se expande.** Quien firma el aviso suele ser un escribano o un estudio
  que firma cientos de avisos de sociedades sin relación. Expandirlo une todo con todo.
- **Corte de hubs.** Una persona con más de N sociedades se registra como nodo pero **no se expande**,
  y queda marcada. N es un parámetro.
- **Límites:** `max_profundidad` y `max_nodos`. Al llegar al límite la exploración se detiene y la red lo
  indica, para que no parezca completa.
- **Nodo truncado.** Si `buscar_persona` devuelve el tope del timeline (100 resultados), el nodo se marca
  como truncado: faltan vínculos que no se pueden saber.

## Problemas conocidos

Salen de lo observado en el timeline. Hay que resolverlos o al menos señalarlos en el resultado.

1. **Los tags no están pareados.** En un aviso vimos 3 DNI y 3 integrantes en listas separadas. Parece
   que van en el mismo orden, pero **no está verificado**. Hasta comprobarlo, un DNI se asocia a la
   sociedad y no a un nombre concreto. Es lo primero a validar contra avisos reales.
2. **El DNI no identifica del todo.** Una persona puede figurar con DNI en un aviso y con CUIT en otro.
   Los 8 dígitos del DNI están dentro del CUIT, así que se puede normalizar a DNI, pero algunos casos
   serán dudosos y hay que marcarlos.
3. **`tags.cuit` está incompleto.** En los dos avisos de PIZZA DEL SUR estaba vacío. No se puede contar
   con él para identificar sociedades.
4. **El nombre del registro no siempre es el del timeline.** `bora_historia.buscar_por_cuit` ya lo
   maneja (abreviaturas y formas societarias).
5. **Costo.** Hay una pausa de 0,5 s entre consultas. Una red de profundidad 2 puede ser cientos de
   consultas. De ahí la cache y los límites.
6. **Homónimos.** Dos sociedades con el mismo nombre se confunden si la identidad es solo el nombre.
   Usar el CUIT cuando esté disponible.
7. **El timeline tiene huecos y retraso.** Faltan avisos y los más recientes no figuran. La red es lo
   que el timeline sabe, no necesariamente la realidad.

## Primera versión

- `Explorador` con profundidad 1 y 2, filtro de roles y corte de hubs.
- `Red` con exportación a `networkx`.
- Cache de consultas.
- Verificar primero el pareo DNI-nombre (problema 1) y probar con el CUIT 30715268546.

## Fuera de alcance

- Análisis de la red (centralidad, comunidades).
- Decidir si una red es un "grupo económico".
- Cualquier fuente que no sea el timeline del BORA.
