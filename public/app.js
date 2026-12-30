const $ = (id) => document.getElementById(id);
const brl = (v) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => `&#${c.codePointAt(0)};`);

const FRETE_GRATIS = 80;
const ETAPAS = ["novo", "preparando", "saiu para entrega", "entregue"];

let menu = { taxaEntrega: 6, itens: [] };
let carrinho = {}; // { [id]: { qtd: number, obs: string } }
let categoria = "Todos";
let cadastro = false;
let itemEditando = null;
let usuario = JSON.parse(localStorage.getItem("usuario") || "null");
let relogio;

function calcularTotais() {
  const escolhidos = menu.itens.filter((i) => carrinho[i.id]?.qtd > 0);
  const subtotal = escolhidos.reduce((s, i) => s + i.preco * carrinho[i.id].qtd, 0);
  const quantos = escolhidos.reduce((s, i) => s + carrinho[i.id].qtd, 0);
  const taxa = !quantos || subtotal >= FRETE_GRATIS ? 0 : menu.taxaEntrega;
  return { escolhidos, subtotal, taxa, total: subtotal + taxa, quantos };
}

function botoes(id) {
  const qtd = carrinho[id]?.qtd || 0;
  return `<div class="qtd">
    <button type="button" data-id="${esc(id)}" data-n="-1" aria-label="Remover">−</button>
    <span>${qtd}</span>
    <button type="button" data-id="${esc(id)}" data-n="1" aria-label="Adicionar">+</button>
  </div>`;
}

function desenharFrete(subtotal, quantos) {
  const falta = Math.max(0, FRETE_GRATIS - subtotal);
  const pct = Math.min(100, (subtotal / FRETE_GRATIS) * 100);
  $("frete-barra").style.width = `${pct}%`;
  if (!quantos) $("frete-texto").textContent = `Frete grátis a partir de ${brl(FRETE_GRATIS)}.`;
  else if (falta === 0) $("frete-texto").textContent = "Você desbloqueou frete grátis!";
  else $("frete-texto").textContent = `Faltam ${brl(falta)} para frete grátis.`;
}

function desenhar() {
  const busca = $("busca").value.trim().toLowerCase();
  $("conta").textContent = usuario ? `Sair (${usuario.nome.split(" ")[0]})` : "Entrar";

  const cats = ["Todos", ...new Set(menu.itens.map((i) => i.categoria))];
  $("categorias").innerHTML = cats
    .map((c) => `<button type="button" data-cat="${esc(c)}" aria-pressed="${c === categoria}">${esc(c)}</button>`)
    .join("");

  const filtrados = menu.itens.filter(
    (i) => (categoria === "Todos" || i.categoria === categoria) &&
      (i.nome.toLowerCase().includes(busca) || i.descricao.toLowerCase().includes(busca))
  );

  $("menu").innerHTML = filtrados.length
    ? filtrados.map((i) => `
      <article class="card item-card">
        <div class="item-info">
          <div>
            <h3>${esc(i.nome)}</h3>
            <p>${esc(i.descricao)}</p>
          </div>
          <div class="item-rodape">
            <span class="preco">${brl(i.preco)}</span>
            <button type="button" class="obs-btn" data-obs="${esc(i.id)}">${carrinho[i.id]?.obs ? "Editar obs" : "+ Obs"}</button>
            ${botoes(i.id)}
          </div>
        </div>
        <div class="item-midia">
          ${esc(i.emoji)}
          <img src="fotos/${esc(i.id)}.jpg" alt="${esc(i.nome)}" loading="lazy">
        </div>
      </article>`).join("")
    : `<p class="mut">Nenhum item encontrado.</p>`;

  const { escolhidos, subtotal, taxa, total, quantos } = calcularTotais();
  desenharFrete(subtotal, quantos);

  $("barra").hidden = !quantos;
  $("barra").textContent = `Ver sacola (${quantos}) • ${brl(total)}`;

  $("carrinho").innerHTML = escolhidos.length
    ? escolhidos.map((i) => {
        const item = carrinho[i.id];
        return `<div class="sacola-linha">
          <div>
            <b>${esc(i.nome)}</b>
            ${item.obs ? `<div class="sacola-obs">Obs: ${esc(item.obs)}</div>` : ""}
          </div>
          ${botoes(i.id)}
        </div>`;
      }).join("") +
      `<p class="mut">Subtotal: ${brl(subtotal)} • Entrega: ${taxa ? brl(taxa) : "Grátis"}<br><b>Total: ${brl(total)}</b></p>`
    : `<p class="mut">Escolha os itens no cardápio.</p>`;
}

function alterarQtd(id, delta) {
  const atual = carrinho[id] || { qtd: 0, obs: "" };
  const nova = Math.min(50, Math.max(0, atual.qtd + delta));
  if (!nova) delete carrinho[id];
  else carrinho[id] = { ...atual, qtd: nova };
  desenhar();
}

document.body.addEventListener("click", (e) => {
  const { id, n, cat, obs } = e.target.dataset;
  if (cat) { categoria = cat; desenhar(); }
  else if (id && n) alterarQtd(id, Number(n));
  else if (obs) {
    const prato = menu.itens.find((p) => p.id === obs);
    if (!prato) return;
    itemEditando = prato.id;
    $("item-titulo").textContent = prato.nome;
    $("item-desc").textContent = prato.descricao;
    $("item-obs").value = carrinho[prato.id]?.obs || "";
    $("item-modal").showModal();
  }
});

$("item-cancelar").onclick = () => $("item-modal").close();
$("item-form").onsubmit = (e) => {
  e.preventDefault();
  if (!itemEditando) return;
  const obs = $("item-obs").value.trim();
  const atual = carrinho[itemEditando] || { qtd: 1, obs: "" };
  carrinho[itemEditando] = { qtd: Math.max(1, atual.qtd), obs };
  $("item-modal").close();
  desenhar();
};

$("busca").oninput = desenhar;
$("barra").onclick = () => document.querySelector(".sacola").scrollIntoView({ behavior: "smooth" });

async function enviar(url, dados) {
  const r = await fetch(url, {
    method: "POST",
    credentials: "same-origin",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(dados),
  });
  const resposta = await r.json();
  if (!r.ok) throw new Error(resposta.erro || "Erro na requisição.");
  return resposta;
}

async function sair() {
  await fetch("/api/sair", { method: "POST", credentials: "same-origin", headers: { "Content-Type": "application/json" }, body: "{}" }).catch(() => {});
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

$("acesso").onsubmit = async (e) => {
  e.preventDefault();
  try {
    usuario = await enviar(cadastro ? "/api/cadastro" : "/api/login", Object.fromEntries(new FormData(e.target)));
    localStorage.setItem("usuario", JSON.stringify(usuario));
    if (usuario.papel === "vendedor") return location.assign("vendedor.html");
    e.target.reset();
    $("janela").close();
    desenhar();
  } catch (erro) { $("erro").textContent = erro.message; }
};

function stepperHtml(statusAtual) {
  if (statusAtual === "cancelado") return `<p class="pill">Pedido cancelado</p>`;
  const idx = Math.max(0, ETAPAS.indexOf(statusAtual));
  return `<div class="stepper">${ETAPAS.map((et, i) => `<div class="step ${i <= idx ? "ativo" : ""}">${esc(et)}</div>`).join("")}</div>`;
}

$("ok").onclick = () => $("pagamento").close();
$("meus").onclick = async () => {
  if (!usuario) return $("janela").showModal();
  const r = await fetch("/api/meus-pedidos", { credentials: "same-origin" });
  if (r.status === 401) { await sair(); return $("janela").showModal(); }
  const pedidos = await r.json();
  $("tela").innerHTML = "<h2>Meus pedidos</h2>" + (pedidos.length
    ? pedidos.map((p) => `
      <div class="card">
        <b>#${p.id} • ${p.itens.map((i) => `${i.qtd}x ${esc(i.nome)}`).join(", ")}</b>
        <div class="mut">${brl(p.total)} • ${esc(p.pagamento)}</div>
        ${stepperHtml(p.status)}
      </div>`).join("")
    : `<p class="mut">Você ainda não fez pedidos.</p>`);
  $("pagamento").showModal();
};

const campos = () => $("pedido").elements;
function passo(pagando) {
  $("entrega").hidden = pagando;
  $("pagar").hidden = $("pagar").disabled = !pagando;
  $("passo").textContent = pagando ? "Passo 2 de 2 • Pagamento" : "Passo 1 de 2 • Entrega";
  $("falha").textContent = "";
}

$("continuar").onclick = () => {
  if (!Object.keys(carrinho).length) return ($("aviso").textContent = "Sua sacola está vazia.");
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
  $("total").textContent = `Total: ${brl(calcularTotais().total)}`;
  passo(true);
};
$("pedido").onchange = (e) => {
  if (e.target.name === "pagamento") {
    $("cartao").hidden = !e.target.value.startsWith("Cartão");
    $("troco").hidden = e.target.value !== "Dinheiro";
  }
};

campos().cep.onchange = async (e) => {
  const cep = e.target.value.replace(/\D/g, "");
  if (cep.length !== 8) return;
  try {
    const d = await (await fetch(`https://viacep.com.br/ws/${cep}/json/`)).json();
    if (d.erro) return;
    campos().rua.value = d.logradouro;
    campos().bairro.value = d.bairro;
  } catch {
    $("falha").textContent = "Não achei o CEP. Preencha à mão.";
  }
};

function acompanhar(id) {
  clearInterval(relogio);
  const atualizar = async () => {
    const r = await fetch(`/api/pedidos/${id}`, { credentials: "same-origin" });
    if (!r.ok) return;
    const { status } = await r.json();
    $("status-box").innerHTML = `<p>Status: <b>${esc(status)}</b></p>${stepperHtml(status)}`;
  };
  atualizar();
  relogio = setInterval(atualizar, 5000);
}

$("pedido").onsubmit = async (e) => {
  e.preventDefault();
  if ($("pagar").disabled) return $("avancar").click();
  const f = Object.fromEntries(new FormData(e.target));
  const endereco = [f.rua, f.numero, f.bairro, f.complemento, campos().cep.value].filter(Boolean).join(", ");
  const itensPayload = Object.fromEntries(Object.entries(carrinho).map(([id, v]) => [id, v.qtd]));
  const observacoes = Object.fromEntries(Object.entries(carrinho).filter(([, v]) => v.obs).map(([id, v]) => [id, v.obs]));

  $("finalizar").disabled = true;
  try {
    const r = await enviar("/api/pedidos", {
      endereco,
      pagamento: campos().pagamento.value,
      troco: f.troco,
      itens: itensPayload,
      observacoes,
    });
    const pix = r.pix
      ? `<img src="${r.pix.imagem}" alt="QR code Pix" width="220">
         <p class="mut">${r.pix.demo ? "QR code de demonstração." : "Pague no app do banco e aguarde a confirmação."}</p>
         <input readonly value="${esc(r.pix.codigo)}">
         <button type="button" class="ghost" id="copiar">Copiar código</button>`
      : `<p class="mut">Pagamento na entrega.</p>`;

    $("fim").innerHTML = `<h2>Pedido #${r.id} recebido!</h2><p>Total: <b>${brl(r.total)}</b></p>${pix}<div id="status-box"></div>`;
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
  } finally {
    $("finalizar").disabled = false;
  }
};

fetch("/api/menu", { credentials: "same-origin" })
  .then((r) => r.json())
  .then((m) => {
    menu = m;
    $("nome").textContent = document.title = m.nome;
    desenhar();
  })
  .catch(() => { $("nome").textContent = "Falha ao carregar cardápio"; });

document.addEventListener("error", (e) => e.target.matches(".item-midia img") && e.target.remove(), true);