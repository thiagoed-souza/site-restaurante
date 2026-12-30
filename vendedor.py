"""Rotas do vendedor: pedidos e cardápio."""
import secrets

from flask import Blueprint, jsonify

from banco import corpo, db, erro, pedido_json, texto
from contas import exige

vendedor = Blueprint("vendedor", __name__, url_prefix="/api/vendedor")
STATUS = ["novo", "preparando", "saiu para entrega", "entregue", "cancelado"]


@vendedor.get("/pedidos")
@exige("vendedor")
def pedidos(_):
    linhas = db().execute("""SELECT p.*, u.nome, u.telefone FROM pedidos p
                             JOIN usuarios u ON u.id = p.cliente_id ORDER BY p.id DESC""")
    return jsonify([{**pedido_json(p), "nome": p["nome"], "telefone": p["telefone"]} for p in linhas])


@vendedor.patch("/pedidos/<int:pedido_id>")
@exige("vendedor")
def mudar_status(_, pedido_id):
    status = corpo().get("status")
    if status not in STATUS:
        return erro("Status inválido.")
    with db():
        db().execute("UPDATE pedidos SET status = ? WHERE id = ?", (status, pedido_id))
    return jsonify(ok=True)


@vendedor.get("/pratos")
@exige("vendedor")
def pratos(_):
    return jsonify([{**dict(p), "preco": p["preco"] / 100} for p in db().execute("SELECT * FROM pratos")])


@vendedor.post("/pratos")
@exige("vendedor")
def salvar_prato(_):
    """Sem id cria um prato; com id muda o preço e a disponibilidade."""
    b = corpo()
    try:
        preco = round(float(b.get("preco")) * 100)
    except (TypeError, ValueError, OverflowError):
        return erro("Preço inválido.")
    if not 0 < preco <= 100_000:
        return erro("Preço inválido.")
    with db():
        if b.get("id"):
            db().execute("UPDATE pratos SET preco = ?, ativo = ? WHERE id = ?",
                         (preco, bool(b.get("ativo")), texto(b["id"])))
        else:
            nome = texto(b.get("nome"), 60)
            if not nome:
                return erro("Informe o nome do prato.")
            db().execute("INSERT INTO pratos (id, nome, descricao, categoria, emoji, preco) VALUES (?,?,?,?,?,?)",
                         (secrets.token_hex(4), nome, texto(b.get("descricao")),
                          texto(b.get("categoria"), 30) or "Pratos", "🍽️", preco))
    return jsonify(ok=True)