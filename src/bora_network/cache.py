"""Cache en disco de las respuestas del timeline, para no repetir consultas (hay 0,5 s entre cada una)."""
import hashlib
import json
from pathlib import Path
from typing import Optional

from bora_historia import Sociedad


class CacheConsultas:
    def __init__(self, directorio: Path) -> None:
        self.directorio = Path(directorio)
        self.directorio.mkdir(parents=True, exist_ok=True)

    def _ruta(self, tipo: str, clave: str) -> Path:
        return self.directorio / f"{tipo}-{hashlib.sha1(clave.encode()).hexdigest()}.json"

    def leer(self, tipo: str, clave: str) -> Optional[list[Sociedad]]:
        ruta = self._ruta(tipo, clave)
        if not ruta.exists():
            return None
        return [Sociedad.model_validate(s) for s in json.loads(ruta.read_text(encoding="utf-8"))]

    def guardar(self, tipo: str, clave: str, sociedades: list[Sociedad]) -> None:
        datos = [s.model_dump(mode="json") for s in sociedades]
        self._ruta(tipo, clave).write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
