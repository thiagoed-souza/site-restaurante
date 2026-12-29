import base64
import io
import json
import os
import secrets
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

import qrcode
from flask import Flask, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

from pix import gerar_pix

RAIZ = Path(__file__).parent
DADOS = RAIZ / "data"
DADOS.mkdir(exist_ok=True)
MENU = json.loads((RAIZ / "menu.json").read_text(encoding="utf-8"))
SENHA_ADMIN = os.environ.get("ADMIN_SENHA")
STATUS = ["novo", "preparando", "saiu para entrega", "entregue", "cancelado"]
PAGAMENTOS = ["Pix", "Cartão de crédito", "Cartão de débito"]

app = Flask(__name__, static_folder="public", static_url_path="")
app.config["MAX_CONTENT_LENGTH"] = 20_000
sessoes = {}
trava = threading.Lock()


def ler(nome):
    arquivo = DADOS / f"{nome}.json"
    return json.loads(arquivo.read_text(encoding="utf-8")) if arquivo.exists() else []


def gravar(nome, dados):
    (DADOS / f"{nome}.json").write_text(json.dumps(dados, ensure_ascii=False, indent=2), encoding="utf-8")


def corpo():
    dados = request.get_json(silent=True)
    return dados if isinstance(dados, dict) else {}


def texto(valor):
    return valor.strip()[:200] if isinstance(valor, str) else ""


def erro(mensagem, codigo=400):
    return jsonify(erro=mensagem), codigo


def logado():
    usuario_id = sessoes.get(request.headers.get("x-token"))
    return next((u for u in ler("usuarios") if u["id"] == usuario_id), None)


def entrar(usuario):
    token = secrets.token_hex(32)
    sessoes[token] = usuario["id"]
    return jsonify(token=token, nome=usuario["nome"])


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.get("/api/menu")
def cardapio():
    return jsonify(MENU)


@app.post("/api/cadastro")
def cadastro():
    b = corpo()
    nome, telefone, email = texto(b.get("nome")), texto(b.get("telefone")), texto(b.get("email")).lower()
    senha = b.get("senha")
    if not (nome and telefone and "@" in email and isinstance(senha, str) and 8 <= len(senha) <= 100):
        return erro("Preencha tudo. A senha precisa de 8 caracteres ou mais.")
    with trava:
        usuarios = ler("usuarios")
        if any(u["email"] == email for u in usuarios):
            return erro("E-mail já cadastrado.", 409)
        usuario = {"id": str(uuid.uuid4()), "nome": nome, "telefone": telefone,
                   "email": email, "senha": generate_password_hash(senha)}
        gravar("usuarios", usuarios + [usuario])
    return entrar(usuario)


@app.post("/api/login")
def login():
    b = corpo()
    email, senha = texto(b.get("email")).lower(), b.get("senha")
    usuario = next((u for u in ler("usuarios") if u["email"] == email), None)
    if not usuario or not isinstance(senha, str) or not check_password_hash(usuario["senha"], senha):
        return erro("E-mail ou senha incorretos.", 401)
    return entrar(usuario)


@app.post("/api/pedidos")
def novo_pedido():
    cliente = logado()
    if not cliente:
        return erro("Entre na sua conta para pedir.", 401)
    b = corpo()
    endereco, pagamento = texto(b.get("endereco")), b.get("pagamento")
    carrinho = b.get("itens") if isinstance(b.get("itens"), dict) else {}
    # O total é calculado aqui: nunca confie no preço enviado pelo navegador.
    cardapio_por_id = {i["id"]: i for i in MENU["itens"]}
    itens = []
    for item_id, qtd in carrinho.items():
        item = cardapio_por_id.get(item_id)
        if not item or type(qtd) is not int or not 1 <= qtd <= 50:
            return erro("Item inválido no carrinho.")
        itens.append({"nome": item["nome"], "preco": item["preco"], "qtd": qtd})
    if not (endereco and itens and pagamento in PAGAMENTOS):
        return erro("Preencha todos os dados do pedido.")
    total = sum(i["preco"] * i["qtd"] for i in itens) + MENU["taxaEntrega"]
    pedido = {"id": str(uuid.uuid4()), "clienteId": cliente["id"],
              "data": datetime.now(timezone.utc).isoformat(), "status": "novo",
              "nome": cliente["nome"], "telefone": cliente["telefone"],
              "endereco": endereco, "pagamento": pagamento, "itens": itens, "total": total}

    pix = None
    if pagamento == "Pix":
        chave = os.environ.get("PIX_CHAVE")
        codigo = (gerar_pix(chave, total, os.environ.get("PIX_NOME", MENU["nome"]),
                            os.environ.get("PIX_CIDADE", "BRASIL"))
                  if chave else "DEMONSTRACAO - NAO E UM PIX - NAO PAGUE")
        png = io.BytesIO()
        qrcode.make(codigo).save(png, format="PNG")
        imagem = "data:image/png;base64," + base64.b64encode(png.getvalue()).decode()
        pix = {"codigo": codigo, "demo": not chave, "imagem": imagem}

    with trava:
        gravar("pedidos", ler("pedidos") + [pedido])
    return jsonify(id=pedido["id"], total=total, pix=pix), 201


@app.get("/api/meus-pedidos")
def meus_pedidos():
    cliente = logado()
    if not cliente:
        return erro("Entre na sua conta.", 401)
    return jsonify([p for p in reversed(ler("pedidos")) if p.get("clienteId") == cliente["id"]])


@app.get("/api/pedidos/<pedido_id>")
def status_pedido(pedido_id):
    cliente = logado()
    pedido = next((p for p in ler("pedidos") if p["id"] == pedido_id), None)
    if not cliente or not pedido or pedido.get("clienteId") != cliente["id"]:
        return erro("Pedido não encontrado.", 404)
    return jsonify(status=pedido["status"])


def bloqueio_admin():
    if not SENHA_ADMIN:
        return erro("Defina ADMIN_SENHA no servidor.", 503)
    if not secrets.compare_digest(request.headers.get("x-senha", "").encode(), SENHA_ADMIN.encode()):
        return erro("Senha incorreta.", 401)
    return None


@app.get("/api/admin/pedidos")
def admin_listar():
    return bloqueio_admin() or jsonify(ler("pedidos")[::-1])


@app.patch("/api/admin/pedidos/<pedido_id>")
def admin_status(pedido_id):
    if bloqueio := bloqueio_admin():
        return bloqueio
    status = corpo().get("status")
    with trava:
        pedidos = ler("pedidos")
        pedido = next((p for p in pedidos if p["id"] == pedido_id), None)
        if not pedido or status not in STATUS:
            return erro("Pedido ou status inválido.")
        pedido["status"] = status
        gravar("pedidos", pedidos)
    return jsonify(pedido)


if __name__ == "__main__":
    porta = int(os.environ.get("PORT", 3000))
    print(f"Site em http://localhost:{porta}")
    app.run(port=porta)
