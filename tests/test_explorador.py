from bora_historia import Busqueda, Estado, Sociedad

from bora_network import BoraNetwork
from bora_network.identidad import dni_de


def _soc(nombre, *avisos):
    return Sociedad.desde_api({"razon_social": nombre, "items": [{"avisos": [
        {"id_aviso": i, "fecha_publicado": "01-01-2020", "tags": tags} for i, tags in avisos]}]})


class FakeTimeline:
    def __init__(self, sociedades, personas):
        self.sociedades, self.personas, self.consultas = sociedades, personas, []

    def buscar_por_cuit(self, cuit):
        s = self.sociedades[cuit]
        return Busqueda(consulta=cuit, consulta_enviada=cuit, estado=Estado.ENCONTRADA, sociedades=[s])

    def buscar_persona(self, dni):
        self.consultas.append(dni)
        return self.personas[dni]


def _mundo():
    a = _soc("A SRL", ("1", {"dni": ["1111111", "2222222"], "integrante": ["x", "y"], "firmante": ["esc"]}))
    b = _soc("B SA", ("2", {"dni": ["2222222"], "autoridad_designada": ["y"]}),
             ("3", {"dni": ["9999999"], "firmante": ["esc"]}))
    return FakeTimeline({"30": a}, {"1111111": [a], "2222222": [a, b]})


def test_dni_de_cuit_y_sociedad():
    assert dni_de("20-04123456-3") == "4123456"
    assert dni_de("30-71526854-6") is None
    assert dni_de("20426655") == "20426655"


def test_profundidad_1_son_las_personas():
    red = BoraNetwork(timeline=_mundo()).explorar(cuit="30", max_profundidad=1)
    assert {n.clave for n in red.nodos if n.tipo == "persona"} == {"1111111", "2222222"}
    assert not red.completa  # las personas quedaron sin expandir


def test_profundidad_2_llega_a_otras_sociedades_y_firmante_no_vincula():
    red = BoraNetwork(timeline=_mundo()).explorar(cuit="30", max_profundidad=2)
    assert {n.clave for n in red.nodos if n.tipo == "sociedad"} == {"A SRL", "B SA"}
    assert "9999999" not in {n.clave for n in red.nodos}  # aviso 3 solo tiene firmante
    assert {v.id_aviso for v in red.vinculos} == {"1", "2"}


def test_hub_no_se_expande():
    t = _mundo()
    red = BoraNetwork(timeline=t, max_sociedades_por_persona=1).explorar(cuit="30", max_profundidad=2)
    assert [n.clave for n in red.no_expandidos] == ["2222222"]
    assert "B SA" not in {n.clave for n in red.nodos}


def test_max_nodos_marca_incompleta():
    red = BoraNetwork(timeline=_mundo()).explorar(cuit="30", max_profundidad=2, max_nodos=2)
    assert len(red.nodos) == 2 and not red.completa
