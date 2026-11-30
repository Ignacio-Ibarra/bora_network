import argparse
import json
import sys
from typing import Optional, Sequence

from bora_historia import TimelineError

from bora_network.client import BoraNetwork


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bora-network", description="Red de sociedades y personas del BORA")
    sub = parser.add_subparsers(dest="comando", required=True)
    p = sub.add_parser("explorar", help="Explora la red desde una sociedad o persona")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--cuit", help="CUIT de la sociedad semilla")
    g.add_argument("--nombre", help="Nombre de la sociedad semilla")
    g.add_argument("--persona", help="DNI o CUIT de la persona semilla")
    p.add_argument("--profundidad", type=int, default=1)
    p.add_argument("--max-nodos", type=int, default=500)
    p.add_argument("--max-sociedades-por-persona", type=int, default=50,
                   help="Corte de hubs: una persona con más sociedades no se expande")
    p.add_argument("--cache-dir", default=None, help="Directorio de cache de consultas")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = _parser().parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    try:
        red = BoraNetwork(
            max_sociedades_por_persona=args.max_sociedades_por_persona, cache_dir=args.cache_dir,
        ).explorar(
            cuit=args.cuit, nombre=args.nombre, persona=args.persona,
            max_profundidad=args.profundidad, max_nodos=args.max_nodos,
        )
    except (TimelineError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)
    print(json.dumps(red.model_dump(mode="json"), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
