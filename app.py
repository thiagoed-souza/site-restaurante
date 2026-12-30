"""Ponto de partida: configura o Flask e junta as partes."""
import os
import secrets
from datetime import timedelta

from flask import Flask, request

from banco import criar_banco, erro, fechar
from contas import contas
from loja import loja
from vendedor import vendedor

app = Flask(__name__, static_folder="public", static_url_path="")
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
    MAX_CONTENT_LENGTH=20_000,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=bool(os.environ.get("RENDER")),
    PERMANENT_SESSION_LIFETIME=timedelta(hours=8),
)
for parte in (contas, loja, vendedor):
    app.register_blueprint(parte)
app.teardown_appcontext(fechar)
criar_banco()


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.before_request
def so_json():
    if request.path == "/api/webhook/asaas":
        return
    if request.method in ("POST", "PATCH") and not request.is_json:
        return erro("Envie os dados em JSON.", 415)


@app.after_request
def cabecalhos(resposta):
    resposta.headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' data: https:; "
        "connect-src 'self' https://viacep.com.br; frame-ancestors 'none'"
    )
    resposta.headers["X-Content-Type-Options"] = "nosniff"
    return resposta


if __name__ == "__main__":
    porta = int(os.environ.get("PORT", 3000))
    print(f"Site em http://localhost:{porta}")
    app.run(port=porta)