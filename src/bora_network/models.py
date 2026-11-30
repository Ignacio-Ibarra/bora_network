"""Objetos de la red. Ver LOGIC.md, sección «Objetos»."""
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, Field

TipoNodo = Literal["persona", "sociedad"]


class NodoId(BaseModel, frozen=True):
    tipo: TipoNodo
    clave: str  # DNI/CUIT de la persona, CUIT o razón social de la sociedad


class Persona(BaseModel):
    id: str
    nombres: list[str] = Field(default_factory=list)


class Vinculo(BaseModel):
    persona: NodoId
    sociedad: NodoId
    rol: str
    id_aviso: str  # evidencia del vínculo
    fecha: Optional[date] = None


class Red(BaseModel):
    nodos: list[NodoId] = Field(default_factory=list)
    vinculos: list[Vinculo] = Field(default_factory=list)
    truncados: list[NodoId] = Field(default_factory=list)  # faltan vínculos (tope del timeline)
    no_expandidos: list[NodoId] = Field(default_factory=list)  # hubs
    completa: bool = True  # False si se cortó por max_nodos / max_profundidad

    def a_networkx(self):
        try:
            import networkx as nx
        except ImportError as exc:
            raise ImportError("Instalar con: uv add 'bora-network[networkx]'") from exc
        g = nx.Graph()
        for n in self.nodos:
            g.add_node(n, tipo=n.tipo)
        for v in self.vinculos:
            g.add_edge(v.persona, v.sociedad, rol=v.rol, id_aviso=v.id_aviso, fecha=v.fecha)
        return g
