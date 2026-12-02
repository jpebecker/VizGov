"""Tests for the ETL rules and the Flask endpoints. Run with: python -m pytest"""

import os
import time

import extract
import main


def test_mr_cols_covers_year_to_date():
    assert extract._mr_cols(1) == ["<MR-1>", "<MR>"]
    assert extract._mr_cols(2) == ["<MR-3>", "<MR-2>", "<MR-1>", "<MR>"]
    assert len(extract._mr_cols(6)) == 12


def test_bimestres_past_year_uses_annual_report():
    assert extract._bimestres(extract.CURRENT_YEAR - 1) == [6]
    current = extract._bimestres(extract.CURRENT_YEAR)
    assert current == sorted(current, reverse=True) and current[-1] == 1


def test_chart_groups_small_items_into_outros():
    data = [{"funcao": f"F{i}", "valor": float(i)} for i in range(1, 11)]
    labels, values, total = extract.chart("despesas", data)
    assert labels[:2] == ["F10", "F9"]
    assert labels[-1] == "Outros" and values[-1] == 1 + 2   # F1 + F2
    assert len(labels) == 9
    assert total == sum(range(1, 11)) == sum(values)


def test_total_receitas():
    data = [{"ORIGEM RECEITA": "A", "VALOR REALIZADO": 1.5}, {"ORIGEM RECEITA": "B", "VALOR REALIZADO": 2}]
    assert extract.total("receitas", data) == 3.5


def test_needs_update(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "DATABASE_DIR", str(tmp_path))
    old_year, this_year = extract.CURRENT_YEAR - 3, extract.CURRENT_YEAR
    assert extract.needs_update("receitas", "SC", this_year)          # missing

    for year in (old_year, this_year):
        extract._save("receitas", "SC", year, [])
    assert not extract.needs_update("receitas", "SC", this_year)      # fresh

    stale = time.time() - (extract.REFRESH_DAYS + 1) * 86400
    for year in (old_year, this_year):
        os.utime(extract.json_path("receitas", "SC", year), (stale, stale))
    assert extract.needs_update("receitas", "SC", this_year)          # still being published
    assert not extract.needs_update("receitas", "SC", old_year)       # closed year


def test_api_shapes(tmp_path, monkeypatch):
    monkeypatch.setattr(extract, "DATABASE_DIR", str(tmp_path))
    year = extract.CURRENT_YEAR - 1
    extract._save("despesas", "SC", year, [{"funcao": "Saúde", "valor": 10.0}])
    extract._save("despesas", "BR", year, [{"funcao": "Saúde", "valor": 100.0}])
    client = main.app.test_client()

    r = client.get(f"/api/despesas?uf=sc&ano={year}").get_json()
    assert r["uf"] == "SC" and r["uf_data"]["total"] == 10.0 and r["total_br"] == 100.0

    assert client.get("/api/historico/despesas?uf=SC").get_json()["anos"] == [year]
    assert client.get("/api/mapa/despesas").get_json()["data"] == {"SC": 10.0}
    assert client.get("/api/invalido").status_code == 404
    assert client.get(f"/despesas?uf=SC&ano={year}").status_code == 200
    assert client.get("/receitas").status_code == 200


def test_format_currency_uses_brazilian_decimal_comma():
    assert extract.format_currency(45_740_000_000) == "R$ 45,74 Bi"
    assert extract.format_currency(1234.5) == "R$ 1.234,50"
