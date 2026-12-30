const $ = (id) => document.getElementById(id);
const brl = (v) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.codePointAt(0)};`);
const STATUS = ["novo", "preparando", "saiu para entrega", "entregue", "cancelado"];

async function api(url, dados, metodo = "POST") {
  const r = await fetch(url, dados && { method: metodo, headers: { "Content-Type": "application/json" }, body: JSON.stringify(dados) });
  const resposta = await r.json();
  if (!r.ok) throw new Error(resposta.erro);
  return resposta;
}

function cartaoPedido(p) {
  const itens = p.itens.map((i) => `${i.qtd}x ${esc(i.nome)}`).join(", ");
  const opcoes = STATUS.map((s) => `<option ${s === p.status ? "selected" : ""}>${s}</option>`).join("");
  const troco = p.troco ? `, troco para ${brl(p.troco)}` : "";
  return `<div class="card"><b>#${p.id} ${esc(p.nome)}</b> (${esc(p.telefone)})<br>${esc(p.endereco)}<br>
    ${itens}<br>${brl(p.total)}, ${esc(p.pagamento)}${troco}
    <select data-pedido="${p.id}" aria-label="Status">${opcoes}</select></div>`;
}

const cartaoPrato = (p) => `<form class="card" data-prato="${esc(p.id)}"><b>${esc(p.nome)}</b>
  <input name="preco" type="number" step="0.01" min="0.01" value="${p.preco}" aria-label="Preço">
  <label><input type="checkbox" name="ativo" ${p.ativo ? "checked" : ""}> Disponível</label>
  <button>Salvar</button></form>`;

async function carregarPedidos() {
  const lista = await api("/api/vendedor/pedidos");
  $("pedidos").innerHTML = lista.map(cartaoPedido).join("") || "<p>Nenhum pedido ainda.</p>";
  $("painel").hidden = false;
  $("login").hidden = true;
}

async function carregarTudo() {
  await carregarPedidos();
  $("pratos").innerHTML = (await api("/api/vendedor/pratos")).map(cartaoPrato).join("");
}

const mostrarErro = (e) => ($("aviso").textContent = e.message);

document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target;
  const dados = Object.fromEntries(new FormData(form));
  try {
    if (form.id === "login") await api("/api/login", dados);
    else await api("/api/vendedor/pratos", { ...dados, id: form.dataset.prato, ativo: "ativo" in dados });
    if (form.id === "novo") form.reset();
    $("aviso").textContent = "";
    await carregarTudo();
  } catch (erro) { mostrarErro(erro); }
});

$("pedidos").onchange = (e) =>
  api(`/api/vendedor/pedidos/${e.target.dataset.pedido}`, { status: e.target.value }, "PATCH").catch(mostrarErro);

setInterval(() => !$("painel").hidden && carregarPedidos().catch(mostrarErro), 15000);
carregarTudo().catch(() => {});