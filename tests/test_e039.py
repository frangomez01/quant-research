"""Regresión corta de la batería [039]: pocos mundos, solo los casos con respuesta inequívoca."""
import pytest

from qr.studies.e039_known_answers import CASES, simulate


@pytest.mark.parametrize("name", ["ruido", "beta_apalancada", "seleccion_sobre_ruido", "look_ahead_t+2",
                                  "normalizacion_muestra_completa", "costes_anulan_ventaja"])
def test_process_rejects(name):
    assert simulate([name], 4, n_boot=100, workers=1)["acepta"].sum() == 0


def test_process_accepts_real_edge():
    assert CASES["ventaja_real_sharpe_2"][1]
    assert simulate(["ventaja_real_sharpe_2"], 6, n_boot=100, workers=1)["acepta"].sum() >= 4


def test_lookahead_needs_the_integrity_gate():
    d = simulate(["look_ahead_t+2"], 3, n_boot=100, workers=1)
    assert d["estadistica"].all() and not d["integridad"].any()
