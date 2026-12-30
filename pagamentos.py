"""Integração com Asaas: cliente, cobrança Pix (QR Code), Cartão e Webhook."""
import os
from datetime import date, timedelta
import requests

AMBIENTES = {
    "sandbox": "https://api-sandbox.asaas.com/v3",
    "producao": "https://api.asaas.com/v3",
}


def _base_url() -> str:
    amb = os.environ.get("ASAAS_AMBIENTE", "sandbox").strip().lower()
    return AMBIENTES.get(amb, AMBIENTES["sandbox"])


def _headers() -> dict:
    chave = os.environ.get("ASAAS_API_KEY", "").strip()
    if not chave:
        raise RuntimeError("ASAAS_API_KEY não configurada.")
    return {"access_token": chave, "Content-Type": "application/json"}


def _cpf_cnpj_limpo(valor: str) -> str:
    digitos = "".join(c for c in (valor or "") if c.isdigit())
    return digitos if len(digitos) in (11, 14) else "00000000000"


def obter_ou_criar_cliente(nome: str, email: str, telefone: str, cpf_cnpj: str = "") -> str:
    base = _base_url()
    r = requests.get(f"{base}/customers", params={"email": email}, headers=_headers(), timeout=15)
    if r.ok:
        dados = r.json().get("data") or []
        if dados:
            return dados[0]["id"]

    payload = {
        "name": nome,
        "email": email,
        "mobilePhone": "".join(c for c in (telefone or "") if c.isdigit())[:11] or None,
        "cpfCnpj": _cpf_cnpj_limpo(cpf_cnpj),
    }
    resp = requests.post(f"{base}/customers", json=payload, headers=_headers(), timeout=15)
    corpo = resp.json()
    if resp.status_code not in (200, 201):
        raise RuntimeError(corpo.get("errors", [{}])[0].get("description", "Erro ao criar cliente no Asaas."))
    return corpo["id"]


def criar_cobranca_asaas(
    pedido_id: int,
    valor: float,
    billing_type: str,  # "PIX" ou "CREDIT_CARD"
    customer_id: str,
    descricao: str,
) -> dict:
    base = _base_url()
    vencimento = (date.today() + timedelta(days=1)).isoformat()
    payload = {
        "customer": customer_id,
        "billingType": billing_type,
        "value": round(float(valor), 2),
        "dueDate": vencimento,
        "description": descricao,
        "externalReference": str(pedido_id),
    }
    resp = requests.post(f"{base}/payments", json=payload, headers=_headers(), timeout=15)
    cobranca = resp.json()
    if resp.status_code not in (200, 201):
        raise RuntimeError(cobranca.get("errors", [{}])[0].get("description", "Erro ao criar cobrança no Asaas."))

    resultado = {
        "cobranca_id": cobranca["id"],
        "invoice_url": cobranca.get("invoiceUrl"),
    }

    if billing_type == "PIX":
        qr = requests.get(f"{base}/payments/{cobranca['id']}/pixQrCode", headers=_headers(), timeout=15)
        if qr.ok:
            dados_qr = qr.json()
            resultado["pix"] = {
                "codigo": dados_qr.get("payload", ""),
                "imagem": "data:image/png;base64," + dados_qr.get("encodedImage", ""),
                "demo": False,
            }
    return resultado