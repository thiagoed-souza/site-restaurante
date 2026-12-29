<img width="905" height="817" alt="image" src="https://github.com/user-attachments/assets/bf432a3f-9f16-4601-8c3b-878e3da6f8e3" /># 🍽️ Sabor da Casa: site de pedidos

Aplicação web de pedidos para um restaurante, feita como projeto de portfólio.

**Demonstração:** [LINK_DO_SITE] (https://site-restaurante-ki6p.onrender.com/)

> É uma demonstração: use dados fictícios. A versão gratuita pode demorar cerca de um minuto para abrir.

## Funcionalidades

- Cardápio responsivo com busca e categorias
- Cadastro e login (senhas armazenadas como hash)
- Carrinho, endereço com busca por CEP e acompanhamento do pedido
- QR code Pix (demonstração) e cartão simulado
- Painel do restaurante para atualizar o status dos pedidos

## Tecnologias

Python, Flask, HTML, CSS e JavaScript.

## Como rodar (Windows)

    py -m venv .venv
    .\.venv\Scripts\python.exe -m pip install -r requirements.txt
    $env:ADMIN_SENHA="escolha-uma-senha"
    .\.venv\Scripts\python.exe app.py

Loja em (https://site-restaurante-ki6p.onrender.com/) e painel em (https://site-restaurante-ki6p.onrender.com/admin.html).

## Limitações

- Dados gravados em arquivos JSON; no plano gratuito de hospedagem eles são apagados periodicamente.
- Sessões em memória, sem limite de tentativas de login.
- Não há cobrança real. Para uso comercial são necessários banco de dados, provedor de pagamentos e aviso de privacidade (LGPD).
