"""Punto de entrada para usar bora_network como librería (y desde bora_explorer)."""
from pathlib import Path
from typing import Optional, Union

from bora_historia import TimelineClient

from bora_network.cache import CacheConsultas
from bora_network.explorador import ROLES_VINCULO, Explorador
from bora_network.models import Red


class BoraNetwork:
    def __init__(
        self,
        timeline: Optional[TimelineClient] = None,
        roles: tuple[str, ...] = ROLES_VINCULO,
        max_sociedades_por_persona: int = 50,  # corte de hubs
        cache_dir: Optional[Union[str, Path]] = None,
    ) -> None:
        self.timeline = timeline or TimelineClient()
        self.roles = roles
        self.max_sociedades_por_persona = max_sociedades_por_persona
        self.cache = CacheConsultas(Path(cache_dir)) if cache_dir else None

    def explorar(
        self,
        *,
        cuit: Optional[str] = None,
        nombre: Optional[str] = None,
        persona: Optional[str] = None,
        max_profundidad: int = 1,
        max_nodos: int = 500,
    ) -> Red:
        """Explora la red por capas desde una semilla (sociedad por cuit/nombre, o persona por DNI/CUIT)."""
        return Explorador(
            self.timeline,
            roles=self.roles,
            max_sociedades_por_persona=self.max_sociedades_por_persona,
            max_profundidad=max_profundidad,
            max_nodos=max_nodos,
            cache=self.cache,
        ).explorar(cuit=cuit, nombre=nombre, persona=persona)
