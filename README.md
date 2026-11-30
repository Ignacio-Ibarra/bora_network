# bora-network

Red de sociedades y personas a partir de los avisos del Boletín Oficial. Ver [LOGIC.md](LOGIC.md).

## Instalación

    uv add "bora-network @ git+https://github.com/Ignacio-Ibarra/bora_network"

## Uso como librería

    from bora_network import BoraNetwork

    cliente = BoraNetwork()
    red = cliente.explorar(cuit="30715268546", max_profundidad=2)

## Línea de comando

    bora-network explorar --cuit 30715268546 --profundidad 2
