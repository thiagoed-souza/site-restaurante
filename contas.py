"""Cadastro, login e permissões (cliente ou vendedor)."""
import os
import secrets
import time
from functools import wraps

from flask import Blueprint, jsonify, session
from werkzeug.security import check_password_hash, generate_password_hash

from banco import corpo, db, erro, texto

contas = Blueprint("contas", __name__)
falhas = {}  # e-mail -> horários das tentativas erradas


def usuario_atual():
    return db().execute("SELECT * FROM usuarios WHERE id = ?", (session.get("uid"),)).fetchone()


def exige(papel):
    """Decorador: só deixa passar quem está logado com o papel certo."""
    def decorar(funcao):
        @wraps(funcao)
        def protegida(*args, **kwargs):
            usuario = usuario_atual()
            if not usuario:
                return erro("Entre na sua conta.", 401)
            if usuario["papel"] != papel:
                return erro("Sua conta não tem permissão para isso.", 403)
            return funcao(usuario, *args, **kwargs)
        return protegida
    return decorar


def iniciar_sessao(uid, nome, papel):
    session.clear()
    session.permanent = True
    session["uid"] = uid
    return jsonify(nome=nome, papel=papel)


@contas.post("/api/cadastro")
def cadastro():
    b = corpo()
    nome, telefone = texto(b.get("nome"), 80), texto(b.get("telefone"), 20)
    email, senha = texto(b.get("email")).lower(), b.get("senha")
    if not (nome and telefone and "@" in email and isinstance(senha, str) and 8 <= len(senha) <= 100):
        return erro("Preencha tudo. A senha precisa de 8 caracteres ou mais.")
    papel = "cliente"
    codigo = texto(b.get("codigo"))
    if codigo:  # vendedor precisa do código secreto do restaurante
        certo = os.environ.get("CODIGO_VENDEDOR", "")
        if not certo or not secrets.compare_digest(codigo.encode(), certo.encode()):
            return erro("Código de vendedor inválido.", 403)
        papel = "vendedor"
    if db().execute("SELECT 1 FROM usuarios WHERE email = ?", (email,)).fetchone():
        return erro("E-mail já cadastrado.", 409)
    with db():
        cursor = db().execute(
            "INSERT INTO usuarios (nome, telefone, email, senha, papel) VALUES (?,?,?,?,?)",
            (nome, telefone, email, generate_password_hash(senha), papel))
    return iniciar_sessao(cursor.lastrowid, nome, papel)


@contas.post("/api/login")
def login():
    b = corpo()
    email, senha = texto(b.get("email")).lower(), b.get("senha")
    recentes = [t for t in falhas.get(email, []) if time.time() - t < 300]
    if len(recentes) >= 5:
        return erro("Muitas tentativas. Espere 5 minutos.", 429)
    u = db().execute("SELECT * FROM usuarios WHERE email = ?", (email,)).fetchone()
    if not u or not isinstance(senha, str) or not check_password_hash(u["senha"], senha):
        falhas[email] = recentes + [time.time()]
        return erro("E-mail ou senha incorretos.", 401)
    falhas.pop(email, None)
    return iniciar_sessao(u["id"], u["nome"], u["papel"])


@contas.post("/api/sair")
def sair():
    session.clear()
    return jsonify(ok=True)