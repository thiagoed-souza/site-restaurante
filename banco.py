"""Camada de dados: usa PostgreSQL em produção (DATABASE_URL) e SQLite local."""
import json
import os
import sqlite3
from pathlib import Path

from flask import g, jsonify, request

RAIZ = Path(__file__).parent
BANCO = RAIZ / "data" / "loja.db"
MENU = json.loads((RAIZ / "menu.json").read_text(encoding="utf-8"))
DATABASE_URL = os.environ.get("DATABASE_URL", "").strip()
USA_PG = DATABASE_URL.startswith(("postgres://", "postgresql://"))

if USA_PG:
    import psycopg
    from psycopg.rows import dict_row

ESQUEMA_SQLITE = """
CREATE TABLE IF NOT EXISTS usuarios (
  id INTEGER PRIMARY KEY AUTOINCREMENT, nome TEXT, telefone TEXT, email TEXT UNIQUE,
  senha TEXT, papel TEXT CHECK (papel IN ('cliente', 'vendedor')));
CREATE TABLE IF NOT EXISTS pratos (
  id TEXT PRIMARY KEY, nome TEXT, descricao TEXT, categoria TEXT, emoji TEXT,
  preco INTEGER, ativo INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS pedidos (
  id INTEGER PRIMARY KEY AUTOINCREMENT, cliente_id INTEGER REFERENCES usuarios(id),
  data TEXT DEFAULT CURRENT_TIMESTAMP, status TEXT DEFAULT 'novo',
  endereco TEXT, pagamento TEXT, troco INTEGER, itens TEXT, total INTEGER);
"""

ESQUEMA_PG = """
CREATE TABLE IF NOT EXISTS usuarios (
  id SERIAL PRIMARY KEY, nome TEXT, telefone TEXT, email TEXT UNIQUE,
  senha TEXT, papel TEXT CHECK (papel IN ('cliente', 'vendedor')));
CREATE TABLE IF NOT EXISTS pratos (
  id TEXT PRIMARY KEY, nome TEXT, descricao TEXT, categoria TEXT, emoji TEXT,
  preco INTEGER, ativo INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS pedidos (
  id SERIAL PRIMARY KEY, cliente_id INTEGER REFERENCES usuarios(id),
  data TIMESTAMP DEFAULT CURRENT_TIMESTAMP, status TEXT DEFAULT 'novo',
  endereco TEXT, pagamento TEXT, troco INTEGER, itens TEXT, total INTEGER);
"""


def _sql(query: str) -> str:
    return query.replace("?", "%s") if USA_PG else query


def _conectar():
    if USA_PG:
        url = DATABASE_URL.replace("postgres://", "postgresql://", 1)
        return psycopg.connect(url, row_factory=dict_row)
    BANCO.parent.mkdir(exist_ok=True)
    con = sqlite3.connect(BANCO)
    con.row_factory = sqlite3.Row
    return con


def db():
    if "db" not in g:
        g.db = _conectar()
    return g.db


def consultar(query: str, params=()):
    cur = db().execute(_sql(query), params)
    return cur.fetchall()


def consultar_um(query: str, params=()):
    cur = db().execute(_sql(query), params)
    return cur.fetchone()


def executar(query: str, params=(), retornar_id=False):
    con = db()
    sql = _sql(query)
    if USA_PG and retornar_id:
        row = con.execute(f"{sql} RETURNING id", params).fetchone()
        con.commit()
        return row["id"]
    cur = con.execute(sql, params)
    con.commit()
    return cur.lastrowid


def fechar(_erro=None):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def criar_banco():
    con = _conectar()
    try:
        if USA_PG:
            con.execute(ESQUEMA_PG)
            existe = con.execute("SELECT 1 FROM pratos LIMIT 1").fetchone()
            if not existe:
                for i in MENU["itens"]:
                    con.execute(
                        "INSERT INTO pratos (id, nome, descricao, categoria, emoji, preco) VALUES (%s,%s,%s,%s,%s,%s)",
                        (i["id"], i["nome"], i["descricao"], i["categoria"], i["emoji"], round(i["preco"] * 100)),
                    )
        else:
            with con:
                con.executescript(ESQUEMA_SQLITE)
                if not con.execute("SELECT 1 FROM pratos").fetchone():
                    con.executemany(
                        "INSERT INTO pratos (id, nome, descricao, categoria, emoji, preco) VALUES (?,?,?,?,?,?)",
                        [
                            (i["id"], i["nome"], i["descricao"], i["categoria"], i["emoji"], round(i["preco"] * 100))
                            for i in MENU["itens"]
                        ],
                    )
        con.commit()
    finally:
        con.close()


def corpo():
    dados = request.get_json(silent=True)
    return dados if isinstance(dados, dict) else {}


def texto(valor, limite=200):
    return valor.strip()[:limite] if isinstance(valor, str) else ""


def erro(mensagem, codigo=400):
    return jsonify(erro=mensagem), codigo


def pedido_json(p):
    return {
        "id": p["id"],
        "status": p["status"],
        "endereco": p["endereco"],
        "pagamento": p["pagamento"],
        "troco": p["troco"] / 100 if p["troco"] else None,
        "itens": json.loads(p["itens"]),
        "total": p["total"] / 100,
    }