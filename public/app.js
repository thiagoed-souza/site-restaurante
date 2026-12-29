const $ = (id) => document.getElementById(id);
const brl = (v) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
let menu, carrinho = {}, categoria = "Todos", cadastro = false;
let usuario = JSON.parse(localStorage.getItem("usuario") || "null");

const botoes = (id) => `<span class="qtd"><button data-id="${esc(id)}" data-n="-1" aria-label="Remover">−</button>
  ${carrinho[id] || 0}<button data-id="${esc(id)}" data-n="1" aria-label="Adicionar">+</button></span>`;

function desenhar() {
  const busca = $("busca").value.toLowerCase();
  $("conta").textContent = usuario ? `Sair (${usuario.nome})` : "Entrar";
  $("categorias").innerHTML = ["Todos", ...new Set(menu.itens.map((i) => i.categoria))]
    .map((c) => `<button data-cat="${esc(c)}" aria-pressed="${c === categoria}">${esc(c)}</button>`).join("");
  $("menu").innerHTML = menu.itens
    .filter((i) => (categoria === "Todos" || i.categoria === categoria) && i.nome.toLowerCase().includes(busca))
    .map((i) => `<div class="card"><div class="foto">${esc(i.emoji)}<img src="fotos/${esc(i.id)}.jpg" alt="${esc(i.nome)}" loading="lazy" onerror="this.remove()"></div><b>${esc(i.nome)}</b>
      <p>${esc(i.descricao)}</p><b>${brl(i.preco)}</b> ${botoes(i.id)}</div>`).join("") || "<p>Nada encontrado.</p>";
  const escolhidos = menu.itens.filter((i) => carrinho[i.id]);
  const total = escolhidos.reduce((s, i) => s + i.preco * carrinho[i.id], menu.taxaEntrega);
  const quantos = escolhidos.reduce((s, i) => s + carrinho[i.id], 0);
  $("barra").hidden = !quantos;
  $("barra").textContent = `Ver carrinho (${quantos}): ${brl(total)}`;
  $("carrinho").innerHTML = escolhidos.length
    ? escolhidos.map((i) => `<p>${esc(i.nome)} ${botoes(i.id)}</p>`).join("") +
      `<p>Entrega: ${brl(menu.taxaEntrega)}<br><b>Total: ${brl(total)}</b></p>`
    : "<p>Escolha os itens no cardápio.</p>";
}

document.body.addEventListener("click", (e) => {
  const { id, n, cat } = e.target.dataset;
  if (cat) categoria = cat;
  else if (id) {
    carrinho[id] = Math.min(50, Math.max(0, (carrinho[id] || 0) + Number(n)));
    if (!carrinho[id]) delete carrinho[id];
  } else return;
  desenhar();
});
$("busca").oninput = desenhar;
$("barra").onclick = () => document.querySelector("aside").scrollIntoView({ behavior: "smooth" });

function sair() {
  usuario = null;
  localStorage.removeItem("usuario");
  desenhar();
}
$("conta").onclick = () => (usuario ? sair() : $("janela").showModal());
$("fechar").onclick = () => $("janela").close();
$("trocar").onclick = () => {
  cadastro = !cadastro;
  $("extra").hidden = !cadastro;
  $("titulo").textContent = cadastro ? "Criar conta" : "Entrar";
  $("trocar").textContent = cadastro ? "Já tenho conta" : "Criar conta";
  $("erro").textContent = "";
};

async function enviar(url, dados) {
  const r = await fetch(url, {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-token": usuario?.token || "" },
    body: JSON.stringify(dados),
  });
  const texto = await r.text();
  let resposta = {};
  try { resposta = JSON.parse(texto); } catch {}
  if (!r.ok) {
    if (r.status === 401 && url === "/api/pedidos") { sair(); $("checkout").close(); $("janela").showModal(); }
    throw new Error(resposta.erro || texto || `Erro HTTP ${r.status}`);
  }
  return resposta;
}

$("acesso").onsubmit = async (e) => {
  e.preventDefault();
  try {
    usuario = await enviar(cadastro ? "/api/cadastro" : "/api/login", Object.fromEntries(new FormData(e.target)));
    localStorage.setItem("usuario", JSON.stringify(usuario));
    e.target.reset();
    $("janela").close();
    desenhar();
  } catch (erro) { $("erro").textContent = erro.message; }
};

function mostrar(html) {
  $("tela").innerHTML = html;
  if (!$("pagamento").open) $("pagamento").showModal();
}
$("ok").onclick = () => $("pagamento").close();

$("meus").onclick = async () => {
  if (!usuario) return $("janela").showModal();
  const r = await fetch("/api/meus-pedidos", { headers: { "x-token": usuario.token } });
  if (r.status === 401) { sair(); return $("janela").showModal(); }
  const pedidos = await r.json();
  mostrar("<h2>Meus pedidos</h2>" + (pedidos.map((p) => `<div class="card">
    <b>${p.itens.map((i) => `${i.qtd}x ${esc(i.nome)}`).join(", ")}</b><br>
    ${brl(p.total)}, ${esc(p.pagamento)}<br>Status: ${esc(p.status)}</div>`).join("") || "<p>Você ainda não fez pedidos.</p>"));
};

const campos = () => $("pedido").elements;
let relogio;
function passo(pagando) {
  $("entrega").hidden = pagando;
  $("pagar").hidden = $("pagar").disabled = !pagando;
  $("passo").textContent = pagando ? "Passo 2 de 2: pagamento" : "Passo 1 de 2: entrega";
  $("falha").textContent = "";
}

$("continuar").onclick = () => {
  if (!Object.keys(carrinho).length) return ($("aviso").textContent = "Seu carrinho está vazio.");
  if (!usuario) return $("janela").showModal();
  $("aviso").textContent = "";
  $("pedido").hidden = false;
  $("fim").hidden = true;
  passo(false);
  $("checkout").showModal();
};
$("sairCheckout").onclick = () => $("checkout").close();
$("voltar").onclick = () => passo(false);
$("avancar").onclick = () => {
  if (![...$("entrega").querySelectorAll("input")].every((i) => i.reportValidity())) return;
  const total = menu.itens.reduce((s, i) => s + i.preco * (carrinho[i.id] || 0), menu.taxaEntrega);
  $("total").textContent = `Total: ${brl(total)}`;
  passo(true);
};
$("pedido").onchange = (e) => {
  if (e.target.name === "pagamento") $("cartao").hidden = e.target.value === "Pix";
};

// Busca a rua pelo CEP (serviço público ViaCEP).
campos().cep.onchange = async (e) => {
  const cep = e.target.value.replace(/\D/g, "");
  if (cep.length !== 8) return;
  try {
    const d = await (await fetch(`https://viacep.com.br/ws/${cep}/json/`)).json();
    if (d.erro) return;
    campos().rua.value = d.logradouro;
    campos().bairro.value = d.bairro;
  } catch {
    $("falha").textContent = "Não achei o CEP. Preencha o endereço à mão.";
  }
};

function acompanhar(id) {
  clearInterval(relogio);
  relogio = setInterval(async () => {
    const r = await fetch(`/api/pedidos/${id}`, { headers: { "x-token": usuario?.token || "" } });
    if (r.ok) $("status").textContent = (await r.json()).status;
  }, 5000);
}

$("pedido").onsubmit = async (e) => {
  e.preventDefault();
  if ($("pagar").disabled) return $("avancar").click();
  const f = Object.fromEntries(new FormData(e.target));
  const endereco = [f.rua, f.numero, f.bairro, f.complemento, $("pedido").elements.cep.value].filter(Boolean).join(", ");
  $("finalizar").disabled = true;
  try {
    const r = await enviar("/api/pedidos", { endereco, pagamento: campos().pagamento.value, itens: carrinho });
    const pix = r.pix
      ? `<img src="${r.pix.imagem}" alt="QR code Pix" width="240">
         <p>${r.pix.demo ? "QR code de demonstração: não é um Pix pagável." : "Pague pelo app do seu banco. O restaurante confirma o recebimento."}</p>
         <input readonly value="${esc(r.pix.codigo)}" aria-label="Pix copia e cola">
         <button type="button" id="copiar">Copiar código</button>`
      : "<p>Pagamento com cartão simulado. Nada foi cobrado.</p>";
    $("fim").innerHTML = `<h2>Pedido recebido!</h2><p>Total: ${brl(r.total)}</p>${pix}
      <p>Status do pedido: <b id="status">novo</b></p>`;
    if (r.pix) $("copiar").onclick = async () => {
      await navigator.clipboard.writeText(r.pix.codigo);
      $("copiar").textContent = "Código copiado";
    };
    $("pedido").hidden = true;
    $("fim").hidden = false;
    carrinho = {};
    desenhar();
    acompanhar(r.id);
  } catch (erro) {
    $("falha").textContent = erro.message;
    if (!usuario) $("checkout").close();
  }
  $("finalizar").disabled = false;
};

fetch("/api/menu").then((r) => r.json()).then((m) => {
  menu = m;
  $("nome").textContent = document.title = m.nome;
  desenhar();
}).catch(() => ($("nome").textContent = "Abra o site por http://localhost:3000"));
