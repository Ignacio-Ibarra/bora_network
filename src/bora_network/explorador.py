"""Recorrido por capas (búsqueda en anchura) del grafo bipartito sociedad↔persona. Ver LOGIC.md."""
from typing import Callable, Optional

from bora_historia import TOPE_RESULTADOS, Aviso, Estado, Sociedad, TimelineClient

from bora_network.cache import CacheConsultas
from bora_network.identidad import dni_de
from bora_network.models import NodoId, Red, Vinculo

# `firmante` no crea vínculo: suele ser un escribano que firma cientos de avisos sin relación.
ROLES_VINCULO = ("integrante", "autoridad_designada", "integrante_renunciante")


def nodo_sociedad(s: Sociedad) -> NodoId:
    return NodoId(tipo="sociedad", clave=s.razon_social)


def nodo_persona(dni: str) -> NodoId:
    return NodoId(tipo="persona", clave=dni)


def personas_de_aviso(aviso: Aviso, roles: tuple[str, ...]) -> tuple[list[str], str]:
    """(DNI de las personas del aviso, roles presentes).

    Los tags no están pareados: la lista de DNI y la de nombres no se pueden cruzar (verificado
    contra avisos reales: un mismo DNI aparece al lado de nombres distintos). Por eso el DNI se
    asocia al aviso y no a un nombre, y el rol es el conjunto de roles que el aviso declara.
    Un aviso sin ningún rol de `roles` (p. ej. solo firmante) no genera vínculos.
    """
    presentes = [r for r in roles if getattr(aviso.tags, r)]
    if not presentes:
        return [], ""
    dnis = {d for v in (*aviso.tags.dni, *aviso.tags.cuit) if (d := dni_de(v))}
    return sorted(dnis), "/".join(presentes)


class Explorador:
    def __init__(
        self,
        timeline: TimelineClient,
        *,
        roles: tuple[str, ...] = ROLES_VINCULO,
        max_sociedades_por_persona: int = 50,
        max_profundidad: int = 1,
        max_nodos: int = 500,
        cache: Optional[CacheConsultas] = None,
    ) -> None:
        self.timeline = timeline
        self.roles = roles
        self.max_sociedades_por_persona = max_sociedades_por_persona
        self.max_profundidad = max_profundidad
        self.max_nodos = max_nodos
        self.cache = cache

    # --- consultas (con cache) ---
    def _consulta(self, tipo: str, clave: str, buscar: Callable[[], list[Sociedad]]) -> list[Sociedad]:
        if self.cache:
            hit = self.cache.leer(tipo, clave)
            if hit is not None:
                return hit
        res = buscar()
        if self.cache:
            self.cache.guardar(tipo, clave, res)
        return res

    def _sociedad_semilla(self, cuit: Optional[str], nombre: Optional[str]) -> Sociedad:
        clave = cuit or nombre or ""

        def buscar() -> list[Sociedad]:
            b = self.timeline.buscar_por_cuit(cuit) if cuit else self.timeline.buscar_sociedad(nombre)
            if b.estado is not Estado.ENCONTRADA:
                raise ValueError(f"Semilla {clave!r}: {b.estado.value} (se necesita exactamente una sociedad)")
            return b.sociedades

        return self._consulta("semilla", clave, buscar)[0]

    def _sociedades_de(self, dni: str) -> list[Sociedad]:
        return self._consulta("persona", dni, lambda: self.timeline.buscar_persona(dni))

    # --- recorrido ---
    def explorar(self, *, cuit: Optional[str] = None, nombre: Optional[str] = None,
                 persona: Optional[str] = None) -> Red:
        if sum(x is not None for x in (cuit, nombre, persona)) != 1:
            raise ValueError("Indicar exactamente una semilla: cuit, nombre o persona")

        self._red = Red()
        self._vistos: set[NodoId] = set()
        self._expandidos: set[NodoId] = set()
        self._vinculos: set[tuple[NodoId, NodoId, str]] = set()
        self._sociedades: dict[NodoId, Sociedad] = {}

        if persona is not None:
            dni = dni_de(persona)
            if not dni:
                raise ValueError(f"No es un DNI ni un CUIT de persona: {persona!r}")
            semilla = nodo_persona(dni)
        else:
            s = self._sociedad_semilla(cuit, nombre)
            semilla = nodo_sociedad(s)
            self._sociedades[semilla] = s
        self._agregar(semilla)
        frontera = [semilla]

        for _ in range(self.max_profundidad):
            siguiente: list[NodoId] = []
            for nodo in frontera:
                siguiente += (self._expandir_sociedad(nodo) if nodo.tipo == "sociedad"
                              else self._expandir_persona(nodo))
            frontera = siguiente
        if any(n not in self._expandidos for n in frontera):
            self._red.completa = False  # quedaron nodos sin expandir por max_profundidad
        return self._red

    def _agregar(self, nodo: NodoId) -> bool:
        """Registra el nodo. False si no se pudo por max_nodos (la red queda incompleta)."""
        if nodo in self._vistos:
            return True
        if len(self._vistos) >= self.max_nodos:
            self._red.completa = False
            return False
        self._vistos.add(nodo)
        self._red.nodos.append(nodo)
        return True

    def _vincular(self, p: NodoId, s: NodoId, aviso: Aviso, rol: str) -> None:
        clave = (p, s, aviso.id_aviso)
        if clave not in self._vinculos:
            self._vinculos.add(clave)
            self._red.vinculos.append(Vinculo(persona=p, sociedad=s, rol=rol,
                                              id_aviso=aviso.id_aviso, fecha=aviso.fecha_publicado))

    def _expandir_sociedad(self, nodo: NodoId) -> list[NodoId]:
        """Sociedad → personas. No consulta: los avisos de la sociedad ya se tienen."""
        self._expandidos.add(nodo)
        nuevos: list[NodoId] = []
        for aviso in self._sociedades[nodo].avisos:
            dnis, rol = personas_de_aviso(aviso, self.roles)
            for dni in dnis:
                p = nodo_persona(dni)
                if not self._agregar(p):
                    continue
                self._vincular(p, nodo, aviso, rol)
                if p not in self._expandidos and p not in nuevos:
                    nuevos.append(p)
        return nuevos

    def _expandir_persona(self, nodo: NodoId) -> list[NodoId]:
        """Persona → sociedades (una consulta a `buscar_persona`)."""
        self._expandidos.add(nodo)
        sociedades = self._sociedades_de(nodo.clave)
        if len(sociedades) >= TOPE_RESULTADOS:
            self._red.truncados.append(nodo)  # faltan vínculos que no se pueden saber
        if len(sociedades) > self.max_sociedades_por_persona:
            self._red.no_expandidos.append(nodo)  # hub: se registra pero no se expande
            return []
        nuevos: list[NodoId] = []
        for s in sociedades:
            avisos = [(a, rol) for a in s.avisos
                      for dnis, rol in [personas_de_aviso(a, self.roles)] if nodo.clave in dnis]
            if not avisos:
                continue
            sn = nodo_sociedad(s)
            if not self._agregar(sn):
                continue
            self._sociedades.setdefault(sn, s)
            for a, rol in avisos:
                self._vincular(nodo, sn, a, rol)
            if sn not in self._expandidos and sn not in nuevos:
                nuevos.append(sn)
        return nuevos
