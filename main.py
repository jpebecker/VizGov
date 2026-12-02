"""
main.py — VizGov
================
Flask application: server-side rendered pages and AJAX endpoints.

To populate the database before starting the server:
    python extract.py --all --start 2015

To run the server (set FLASK_DEBUG=1 for the auto-reloader and debugger):
    python main.py
"""

import json
import os
import threading
from datetime import datetime

import extract
from flask import Flask, abort, jsonify, render_template, request

# ─────────────────────────────────────────────────────────────────────────────
# APPLICATION
# ─────────────────────────────────────────────────────────────────────────────

app = Flask(__name__)

UFS_DISPONIVEIS = sorted(extract.ENTES.keys())
TIPOS = ("receitas", "despesas")

UF_NOMES = {
    "BR": "Brasil", "AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas",
    "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal", "ES": "Espírito Santo",
    "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul",
    "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco",
    "PI": "Piauí", "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul",
    "RO": "Rondônia", "RR": "Roraima", "SC": "Santa Catarina", "SP": "São Paulo",
    "SE": "Sergipe", "TO": "Tocantins",
}

# Texts and colors that differ between the two panels (rendered by painel.html)
PAINEIS = {
    "receitas": {
        "titulo": "Receitas", "cor": "success", "hex": "#198754", "rgb": "25,135,84",
        "icone": "bi-piggy-bank",
        "subtitulo": "Origem dos recursos e arrecadação.",
        "titulo_grafico": "Composição da Receita",
        "titulo_total": "Total Arrecadado",
        "titulo_historico": "Evolução Histórica — Total Arrecadado",
        "titulo_tabela": "Detalhamento por Origem",
        "colunas": ("Fonte / Origem", "Valor Realizado (R$)"),
        "paleta": ["#198754", "#20c997", "#0dcaf0", "#0d6efd", "#6610f2", "#d63384", "#ffc107", "#6c757d"],
    },
    "despesas": {
        "titulo": "Despesas", "cor": "danger", "hex": "#dc3545", "rgb": "220,53,69",
        "icone": "bi-wallet2",
        "subtitulo": "Execução orçamentária (valores liquidados) por função de governo.",
        "titulo_grafico": "Despesas por Função",
        "titulo_total": "Total Liquidado",
        "titulo_historico": "Evolução Histórica — Total Liquidado",
        "titulo_tabela": "Detalhamento por Função",
        "colunas": ("Função de Governo", "Valor Liquidado (R$)"),
        "paleta": ["#dc3545", "#fd7e14", "#ffc107", "#d63384", "#6f42c1", "#6c757d", "#20c997", "#0dcaf0", "#0d6efd"],
    },
}

# ─────────────────────────────────────────────────────────────────────────────
# JINJA2 FILTERS AND GLOBAL CONTEXT
# ─────────────────────────────────────────────────────────────────────────────

@app.template_filter("format_brl")
def format_brl_filter(value):
    """Format a float as a BRL currency string: R$ 1.234.567,89"""
    try:
        v = float(value)
        return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except (TypeError, ValueError):
        return "R$ 0,00"


@app.context_processor
def inject_globals():
    return {"current_year": extract.CURRENT_YEAR}

# ─────────────────────────────────────────────────────────────────────────────
# LOCAL DATABASE READER
# ─────────────────────────────────────────────────────────────────────────────

def _load_json(tipo: str, uf: str, year: int) -> tuple[list, str]:
    """
    Load a local JSON file for the given data type, entity, and year.
    Returns (data, formatted_timestamp).
    """
    path = extract.json_path(tipo, uf, year)
    try:
        if not os.path.exists(path):
            return [], "Coleta pendente"
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
        ts = datetime.fromtimestamp(os.path.getmtime(path)).strftime("%d/%m/%Y às %H:%M")
        return data, ts
    except Exception as e:
        app.logger.error("Error loading %s: %s", path, e)
        return [], "Falha ao carregar"


def _years(tipo: str, ufs) -> list[int]:
    """Sorted union of the years available locally for the given entities."""
    anos: set[int] = set()
    for uf in ufs:
        anos |= set(extract.get_available_years(tipo, uf))
    return sorted(anos)

# ─────────────────────────────────────────────────────────────────────────────
# REQUEST HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _year(args) -> int:
    """Parse and validate the 'ano' query parameter; fall back to the current year."""
    try:
        y = int(args.get("ano", extract.CURRENT_YEAR))
        if 2015 <= y <= extract.CURRENT_YEAR:
            return y
    except (ValueError, TypeError):
        pass
    return extract.CURRENT_YEAR


def _uf(args) -> str:
    """Parse and validate the 'uf' query parameter; fall back to 'BR'."""
    uf = args.get("uf", "BR").upper()
    return uf if uf in extract.ENTES else "BR"


def _tipo(tipo: str) -> str:
    if tipo not in TIPOS:
        abort(404)
    return tipo


def _panel_data(tipo: str, uf: str, year: int) -> dict:
    """Data shared by the SSR panels and the /api/<tipo> endpoint."""
    uf_data, ts = _load_json(tipo, uf, year)
    br_data, _ = _load_json(tipo, "BR", year)
    labels, values, total_uf = extract.chart(tipo, uf_data)
    total_br = extract.total(tipo, br_data)
    return {
        "ano":              year,
        "uf":               uf,
        "data_atualizacao": ts,
        "uf_data": {
            "labels":    labels,
            "values":    values,
            "total":     total_uf,
            "total_txt": extract.format_currency(total_uf),
            "tabela":    uf_data,
        },
        "total_br":     total_br,
        "total_br_txt": extract.format_currency(total_br),
    }

# ─────────────────────────────────────────────────────────────────────────────
# PAGES
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/")
def home():
    return render_template("index.html")


@app.route("/sobre")
def about():
    return render_template("about.html")


def _render_panel(tipo: str):
    year, uf = _year(request.args), _uf(request.args)
    nome, valor, _ = extract.CAMPOS[tipo]
    return render_template(
        "painel.html",
        tipo             = tipo,
        p                = PAINEIS[tipo],
        chave_nome       = nome,
        chave_valor      = valor,
        dados            = _panel_data(tipo, uf, year),
        anos_disponiveis = _years(tipo, {"BR", uf})[::-1] or [extract.CURRENT_YEAR],
        ufs_disponiveis  = UFS_DISPONIVEIS,
        uf_nomes         = UF_NOMES,
    )


@app.route("/receitas")
def revenues():
    return _render_panel("receitas")


@app.route("/despesas")
def expenses():
    return _render_panel("despesas")

# ─────────────────────────────────────────────────────────────────────────────
# JSON API
# ─────────────────────────────────────────────────────────────────────────────

@app.route("/api/<tipo>")
def api_panel(tipo: str):
    """{ ano, uf, data_atualizacao, uf_data: {labels, values, total, total_txt, tabela}, total_br, total_br_txt }"""
    return jsonify(_panel_data(_tipo(tipo), _uf(request.args), _year(request.args)))


@app.route("/api/anos/<tipo>")
def api_anos(tipo: str):
    return jsonify({"anos": _years(_tipo(tipo), UFS_DISPONIVEIS)[::-1]})


@app.route("/api/mapa/<tipo>")
def api_mapa(tipo: str):
    """Totals per state for the choropleth map (federal aggregate excluded)."""
    _tipo(tipo)
    if request.args.get("ano"):
        year = _year(request.args)
    else:
        anos = _years(tipo, UFS_DISPONIVEIS)
        year = anos[-1] if anos else extract.CURRENT_YEAR

    result = {}
    for uf in UFS_DISPONIVEIS:
        if uf == "BR":
            continue
        t = extract.total(tipo, _load_json(tipo, uf, year)[0])
        if t > 0:
            result[uf] = round(t, 2)
    return jsonify({"ano": year, "tipo": tipo, "data": result})


@app.route("/api/historico/<tipo>")
def api_historico(tipo: str):
    """{ anos: [...], br: [...], uf: [...], uf_label: "SC" }"""
    _tipo(tipo)
    uf = _uf(request.args)
    anos = _years(tipo, {"BR", uf})
    br = [extract.total(tipo, _load_json(tipo, "BR", y)[0]) for y in anos]
    uf_vals = [extract.total(tipo, _load_json(tipo, uf, y)[0]) for y in anos]
    return jsonify({"anos": anos, "br": br, "uf": uf_vals, "uf_label": uf})

# ─────────────────────────────────────────────────────────────────────────────
# STARTUP ETL  (collect missing or outdated data on server start)
# ─────────────────────────────────────────────────────────────────────────────

def _startup_etl() -> None:
    years = [extract.CURRENT_YEAR - 1, extract.CURRENT_YEAR]
    pending = [
        uf for uf in UFS_DISPONIVEIS
        if any(extract.needs_update(t, uf, y) for t in TIPOS for y in years)
    ]
    if not pending:
        print(f"[VizGov] Data for {years} is up to date — no collection required.")
        return
    print(f"[VizGov] Updating {years} data in background for: {pending}")
    threading.Thread(
        target=extract.collect,
        kwargs={"ufs": pending, "years": years},
        daemon=True,
    ).start()

# ─────────────────────────────────────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    debug = os.environ.get("FLASK_DEBUG") == "1"
    if os.environ.get("WERKZEUG_RUN_MAIN") != "true":
        extract.setup()
        _startup_etl()
    app.run(debug=debug)
