"""Rotas do comprador: cardápio, pedido, pagamento Asaas e acompanhamento."""
import json
import os
import secrets

from flask import Blueprint, jsonify, request

from banco import MENU, corpo, erro, pedido_json, texto
from contas import exige
from pagamentos import criar_cobranca_asaas, obter_ou_criar_cliente

loja = Blueprint("loja", __name__)
PAGAMENTOS = ["Pix", "Dinheiro", "Cartão de crédito", "Cartão de débito"]
FRETE_GRATIS_CENTAVOS = 8000


def _db():
    from banco import db
    return db()


def _sql(query: str) -> str:
    from banco import USA_PG
    return query.replace("?", "%s") if USA_PG else query


def _executar_id(query: str, params: tuple) -> int:
    from banco import USA_PG
    con = _db()
    sql = _sql(query)
    if USA_PG:
        row = con.execute(f"{sql} RETURNING id", params).fetchone()
        con.commit()
        return row["id"]
    cur = con.execute(sql, params)
    con.commit()
    return cur.lastrowid


def _executar(query: str, params: tuple):
    con = _db()
    con.execute(_sql(query), params)
    con.commit()


@loja.get("/api/menu")
def cardapio():
    pratos = _db().execute(_sql("SELECT * FROM pratos WHERE ativo = 1")).fetchall()
    return jsonify(
        nome=MENU["nome"],
        taxaEntrega=MENU["taxaEntrega"],
        itens=[{**dict(p), "preco": p["preco"] / 100} for p in pratos],
    )


@loja.post("/api/pedidos")
@exige("cliente")
def novo_pedido(cliente):
    b = corpo()
    endereco, pagamento = texto(b.get("endereco"), 250), b.get("pagamento")
    cpf_cnpj = texto(b.get("cpf_cnpj"), 20)
    carrinho = b.get("itens") if isinstance(b.get("itens"), dict) else {}
    obs_mapa = b.get("observacoes") if isinstance(b.get("observacoes"), dict) else {}

    itens, subtotal = [], 0
    for prato_id, qtd in carrinho.items():
        prato = _db().execute(
            _sql("SELECT * FROM pratos WHERE id = ? AND ativo = 1"),
            (prato_id,),
        ).fetchone()
        if not prato or type(qtd) is not int or not 1 <= qtd <= 50:
            return erro("Item inválido ou indisponível.")
        obs = texto(obs_mapa.get(prato_id), 140)
        entry = {"nome": prato["nome"], "qtd": qtd}
        if obs:
            entry["obs"] = obs
        itens.append(entry)
        subtotal += prato["preco"] * qtd

    if not (endereco and itens and pagamento in PAGAMENTOS):
        return erro("Preencha todos os dados do pedido.")

    taxa = 0 if subtotal >= FRETE_GRATIS_CENTAVOS else round(MENU["taxaEntrega"] * 100)
    total = subtotal + taxa

    troco = None
    if pagamento == "Dinheiro" and b.get("troco"):
        try:
            troco = round(float(b["troco"]) * 100)
        except (TypeError, ValueError, OverflowError):
            return erro("Valor de troco inválido.")
        if not total <= troco <= 100_000:
            return erro("O troco deve ser para um valor entre o total e R$ 1.000.")

    status_inicial = "novo" if pagamento == "Dinheiro" else "aguardando_pagamento"
    pedido_id = _executar_id(
        "INSERT INTO pedidos (cliente_id, status, endereco, pagamento, troco, itens, total) VALUES (?,?,?,?,?,?,?)",
        (cliente["id"], status_inicial, endereco, pagamento, troco, json.dumps(itens, ensure_ascii=False), total),
    )

    pix = None
    checkout_url = None
    if pagamento != "Dinheiro":
        try:
            customer_id = obter_ou_criar_cliente(
                nome=cliente["nome"],
                email=cliente["email"],
                telefone=cliente["telefone"],
                cpf_cnpj=cpf_cnpj,
            )
            billing_type = "PIX" if pagamento == "Pix" else "CREDIT_CARD"
            cobranca = criar_cobranca_asaas(
                pedido_id=pedido_id,
                valor=total / 100,
                billing_type=billing_type,
                customer_id=customer_id,
                descricao=f"Pedido #{pedido_id} - {MENU['nome']}",
            )
            pix = cobranca.get("pix")
            checkout_url = cobranca.get("invoice_url") if billing_type != "PIX" else None
        except Exception as exc:
            _executar("UPDATE pedidos SET status = 'cancelado' WHERE id = ?", (pedido_id,))
            return erro(str(exc), 502)

    return jsonify(
        id=pedido_id,
        total=total / 100,
        status=status_inicial,
        pix=pix,
        checkout_url=checkout_url,
    ), 201


@loja.post("/api/webhook/asaas")
def webhook_asaas():
    esperado = os.environ.get("ASAAS_WEBHOOK_TOKEN", "").strip()
    recebido = (request.headers.get("asaas-access-token") or "").strip()
    if not esperado or not secrets.compare_digest(recebido.encode(), esperado.encode()):
        return erro("Token de webhook inválido.", 401)

    dados = corpo()
    evento = dados.get("event")
    pagamento = dados.get("payment") if isinstance(dados.get("payment"), dict) else {}
    if evento in ("PAYMENT_RECEIVED", "PAYMENT_CONFIRMED"):
        ref = str(pagamento.get("externalReference") or "").strip()
        if ref.isdigit():
            _executar(
                "UPDATE pedidos SET status = 'novo' WHERE id = ? AND status = 'aguardando_pagamento'",
                (int(ref),),
            )
    return jsonify(ok=True), 200


@loja.get("/api/meus-pedidos")
@exige("cliente")
def meus_pedidos(cliente):
    linhas = _db().execute(
        _sql("SELECT * FROM pedidos WHERE cliente_id = ? ORDER BY id DESC"),
        (cliente["id"],),
    ).fetchall()
    return jsonify([pedido_json(p) for p in linhas])


@loja.get("/api/pedidos/<int:pedido_id>")
@exige("cliente")
def status_pedido(cliente, pedido_id):
    p = _db().execute(
        _sql("SELECT status FROM pedidos WHERE id = ? AND cliente_id = ?"),
        (pedido_id, cliente["id"]),
    ).fetchone()
    return jsonify(status=p["status"]) if p else erro("Pedido não encontrado.", 404)