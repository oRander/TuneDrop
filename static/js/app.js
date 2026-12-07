"use strict";

const $ = (sel) => document.querySelector(sel);

const estado = {
  playlists: [],
  atual: null,
  resultados: [], // { consulta, candidatos, escolhido, marcado }
  ocupado: false,
};

const el = {
  main: $("#main"), topbar: $("#topbar"), topTitle: $("#topTitle"),
  sidebar: $("#sidebar"), scrim: $("#scrim"),
  lista: $("#playlists"), filtro: $("#filtro"), formLink: $("#formLink"), link: $("#link"),
  vazio: $("#vazio"), editor: $("#editor"),
  hero: $("#hero"), heroCover: $("#heroCover"), heroTitle: $("#heroTitle"), heroMeta: $("#heroMeta"), heroKicker: $("#heroKicker"),
  texto: $("#texto"), contador: $("#contador"), btnBuscar: $("#btnBuscar"),
  tracks: $("#tracks"), resumo: $("#resumo"), faixas: $("#lista"),
  barNow: $("#barNow"), barStatus: $("#barStatus"), progress: $("#progress"),
  pular: $("#pularDuplicadas"), btnAdicionar: $("#btnAdicionar"),
  dlg: $("#dlgNova"), toast: $("#toast"),
};

/* ------------------------------------------------------------------ util */

function h(tag, attrs = {}, ...filhos) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const f of filhos.flat()) if (f != null && f !== false) n.append(f);
  return n;
}

function svg(markup) {
  const t = document.createElement("template");
  t.innerHTML = markup.trim();
  return t.content.firstChild;
}

const ICONE_NOTA = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/></svg>';
const ICONE_CHECK = '<svg viewBox="0 0 16 16" fill="#000"><path d="M13.8 3.7a1 1 0 0 1 0 1.4l-7 7a1 1 0 0 1-1.4 0l-3.2-3.2a1 1 0 1 1 1.4-1.4l2.5 2.5 6.3-6.3a1 1 0 0 1 1.4 0z"/></svg>';
const ICONE_MAIS = '<svg viewBox="0 0 16 16" fill="currentColor"><path d="M3 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zm6.5 0a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0zM16 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 0 1 3 0z"/></svg>';

function capa(url, classe, alt = "") {
  if (url) return h("img", { class: classe, src: url, alt, loading: "lazy" });
  const d = h("div", { class: `${classe} cover-fallback` });
  d.append(svg(ICONE_NOTA));
  return d;
}

function plural(n, um, varios) {
  return `${n.toLocaleString("pt-BR")} ${n === 1 ? um : varios}`;
}

function duracao(ms) {
  const s = Math.round(ms / 1000);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

let toastTimer;
function toast(msg, erro = false) {
  el.toast.textContent = msg;
  el.toast.classList.toggle("error", erro);
  el.toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.toast.classList.remove("show"), erro ? 5000 : 3200);
}

async function api(caminho, corpo) {
  const opcoes = corpo === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-Requested-With": "TuneDrop" },
    body: JSON.stringify(corpo),
  };
  let resp;
  try {
    resp = await fetch(caminho, opcoes);
  } catch {
    throw new Error("Sem conexão. Verifique sua internet.");
  }
  if (resp.status === 401) {
    window.location.href = "/login";
    throw new Error("Sessão expirada.");
  }
  const dados = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(dados.erro || "Algo deu errado.");
  return dados;
}

function botaoCarregando(btn, carregando, texto) {
  if (carregando) {
    btn.dataset.texto = btn.textContent;
    btn.replaceChildren(h("span", { class: "spinner" }), texto);
    btn.disabled = true;
  } else {
    btn.textContent = btn.dataset.texto || btn.textContent;
    btn.disabled = false;
  }
}

/* --------------------------------------------------------- cor do hero */

function corPorTexto(texto) {
  let hash = 0;
  for (const c of texto) hash = (hash * 31 + c.charCodeAt(0)) | 0;
  return `hsl(${Math.abs(hash) % 360} 45% 32%)`;
}

function corDaCapa(url) {
  return new Promise((resolve) => {
    if (!url) return resolve(null);
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => {
      try {
        const c = document.createElement("canvas");
        c.width = c.height = 16;
        const ctx = c.getContext("2d");
        ctx.drawImage(img, 0, 0, 16, 16);
        const px = ctx.getImageData(0, 0, 16, 16).data;
        let r = 0, g = 0, b = 0, n = 0;
        for (let i = 0; i < px.length; i += 4) {
          const max = Math.max(px[i], px[i + 1], px[i + 2]);
          const min = Math.min(px[i], px[i + 1], px[i + 2]);
          const peso = 1 + (max - min) / 32; // favorece pixels saturados
          r += px[i] * peso; g += px[i + 1] * peso; b += px[i + 2] * peso; n += peso;
        }
        // escurece para o texto branco continuar legível
        const f = Math.min(1, 150 / Math.max(r / n, g / n, b / n, 1));
        resolve(`rgb(${Math.round(r / n * f)} ${Math.round(g / n * f)} ${Math.round(b / n * f)})`);
      } catch { resolve(null); }
    };
    img.onerror = () => resolve(null);
    img.src = url;
  });
}

/* ----------------------------------------------------------- playlists */

function renderPlaylists() {
  const termo = el.filtro.value.trim().toLocaleLowerCase("pt-BR");
  const itens = estado.playlists.filter((p) => p.nome.toLocaleLowerCase("pt-BR").includes(termo));

  if (!estado.playlists.length) {
    el.lista.replaceChildren(h("li", { class: "pl-meta", style: "padding:8px 16px;white-space:normal" },
      "Você ainda não tem playlists editáveis. Crie uma no botão +."));
    return;
  }
  if (!itens.length) {
    el.lista.replaceChildren(h("li", { class: "pl-meta", style: "padding:8px 16px" }, "Nada encontrado."));
    return;
  }

  el.lista.replaceChildren(...itens.map((p) => h("li", {},
    h("button", {
      class: `pl-item${estado.atual?.id === p.id ? " active" : ""}`,
      onclick: () => selecionar(p),
      "aria-current": estado.atual?.id === p.id ? "true" : null,
    },
      capa(p.capa, "pl-cover"),
      h("div", { class: "pl-info" },
        h("div", { class: "pl-name" }, p.nome),
        h("div", { class: "pl-meta" }, `Playlist • ${p.colaborativa ? "Colaborativa" : p.dono}`),
      ),
    ),
  )));
}

function skeletonPlaylists() {
  el.lista.replaceChildren(...Array.from({ length: 6 }, () => h("li", { class: "pl-item" },
    h("div", { class: "pl-cover skeleton" }),
    h("div", { style: "flex:1" },
      h("div", { class: "skeleton", style: "height:14px;width:70%" }),
      h("div", { class: "skeleton", style: "height:12px;width:40%;margin-top:8px" }),
    ),
  )));
}

async function carregarPlaylists() {
  skeletonPlaylists();
  try {
    estado.playlists = await api("/api/playlists");
    renderPlaylists();
    const salva = localStorage.getItem("tunedrop:playlist");
    const p = estado.playlists.find((x) => x.id === salva);
    if (p) selecionar(p, false);
  } catch (e) {
    el.lista.replaceChildren(h("li", { class: "pl-meta", style: "padding:8px 16px;white-space:normal" }, e.message));
  }
}

async function selecionar(p, fecharMenu = true) {
  estado.atual = p;
  localStorage.setItem("tunedrop:playlist", p.id);
  renderPlaylists();
  renderHero();
  atualizarBarra();
  el.vazio.hidden = true;
  el.editor.hidden = false;
  if (fecharMenu) abrirMenu(false);
  el.main.scrollTo({ top: 0 });

  el.main.style.setProperty("--hero", corPorTexto(p.id));
  const cor = await corDaCapa(p.capa);
  if (cor && estado.atual?.id === p.id) el.main.style.setProperty("--hero", cor);
}

function renderHero() {
  const p = estado.atual;
  el.heroCover.replaceChildren(capa(p.capa, "hero-cover", p.nome));
  el.heroKicker.textContent = p.colaborativa ? "Playlist colaborativa" : p.publica ? "Playlist pública" : "Playlist";
  el.heroTitle.textContent = p.nome;
  el.topTitle.textContent = p.nome;
  const meta = [h("strong", {}, p.dono), "•", plural(p.total, "música", "músicas")];
  if (p.url) meta.push("•", h("a", { href: p.url, target: "_blank", rel: "noopener" }, "Abrir no Spotify"));
  el.heroMeta.replaceChildren(...meta.map((m) => (typeof m === "string" ? h("span", {}, m) : m)));

  el.barNow.replaceChildren(
    capa(p.capa, "pl-cover"),
    h("div", { class: "pl-info" },
      h("div", { class: "pl-name", style: "font-size:14px" }, p.nome),
      h("div", { class: "pl-meta", style: "font-size:12px" }, "Destino"),
    ),
  );
}

async function abrirPorLink(ev) {
  ev.preventDefault();
  const link = el.link.value.trim();
  if (!link) return;
  el.link.disabled = true;
  try {
    const p = await api("/api/playlist", { link });
    if (!estado.playlists.some((x) => x.id === p.id)) {
      estado.playlists.unshift(p);
    }
    el.link.value = "";
    selecionar(p);
  } catch (e) {
    toast(e.message, true);
  } finally {
    el.link.disabled = false;
  }
}

/* -------------------------------------------------------- nova playlist */

function abrirDialogo() {
  $("#nomeNova").value = "";
  $("#publicaNova").checked = false;
  el.dlg.showModal();
  $("#nomeNova").focus();
}

async function criarPlaylist(ev) {
  ev.preventDefault();
  const btn = $("#criarNova");
  botaoCarregando(btn, true, "Criando");
  try {
    const p = await api("/api/playlists", { nome: $("#nomeNova").value, publica: $("#publicaNova").checked });
    estado.playlists.unshift(p);
    el.dlg.close();
    selecionar(p);
    toast(`Playlist "${p.nome}" criada`);
  } catch (e) {
    toast(e.message, true);
  } finally {
    botaoCarregando(btn, false);
  }
}

/* ---------------------------------------------------------------- busca */

function linhas() {
  return el.texto.value.split("\n").map((l) => l.trim()).filter(Boolean);
}

function atualizarContador() {
  const n = linhas().length;
  el.contador.textContent = n ? plural(n, "música", "músicas") : "Nenhuma música";
  el.btnBuscar.disabled = !n || estado.ocupado;
}

async function buscar() {
  if (!linhas().length || estado.ocupado) return;
  estado.ocupado = true;
  botaoCarregando(el.btnBuscar, true, "Buscando");
  el.barStatus.textContent = "Procurando no Spotify...";
  try {
    const res = await api("/api/buscar", { texto: el.texto.value });
    estado.resultados = res.map((r) => ({ ...r, escolhido: 0, marcado: r.candidatos.length > 0 }));
    renderFaixas();
    el.tracks.hidden = false;
    el.tracks.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (e) {
    toast(e.message, true);
  } finally {
    estado.ocupado = false;
    botaoCarregando(el.btnBuscar, false);
    atualizarContador();
    atualizarBarra();
  }
}

function faixaEscolhida(r) {
  return r.candidatos[r.escolhido];
}

function linhaFaixa(r, i) {
  const t = faixaEscolhida(r);

  if (!t) {
    return h("div", { class: "row off", role: "listitem" },
      h("span", { class: "row-idx" }, String(i + 1)),
      h("div", { class: "row-main" },
        capa(null, "row-cover"),
        h("div", { class: "row-text" },
          h("div", { class: "row-title" }, r.consulta),
          h("div", { class: "row-sub badge-missing" }, "Não encontrada no Spotify"),
        ),
      ),
      h("span", { class: "row-album" }),
      h("span", { class: "row-time" }),
      h("span"),
    );
  }

  const linha = h("div", { class: `row${r.marcado ? "" : " off"}`, role: "listitem" });
  const alternar = () => { r.marcado = !r.marcado; linha.classList.toggle("off", !r.marcado); atualizarResumo(); };

  const check = h("button", {
    class: "check", role: "checkbox", "aria-checked": String(r.marcado),
    "aria-label": `Incluir ${t.nome}`, title: "Incluir / remover",
    onclick: (e) => { e.stopPropagation(); alternar(); check.setAttribute("aria-checked", String(r.marcado)); },
  });
  check.append(svg(ICONE_CHECK));

  const mais = h("button", {
    class: "icon-btn more", "aria-label": "Outras versões", title: r.candidatos.length > 1 ? "Trocar versão" : "Detalhes",
    "aria-expanded": "false",
    onclick: (e) => { e.stopPropagation(); abrirVersoes(mais, r, i); },
  });
  mais.append(svg(ICONE_MAIS));

  const sub = h("div", { class: "row-sub" });
  if (t.explicita) sub.append(h("span", { class: "explicit", title: "Explícita" }, "E"));
  sub.append(h("span", {}, t.artistas));

  linha.append(
    h("span", { class: "row-idx" }, String(i + 1)),
    h("div", { class: "row-main" },
      capa(t.capa, "row-cover"),
      h("div", { class: "row-text" },
        h("div", { class: "row-title", title: `Você digitou: ${r.consulta}` }, t.nome),
        sub,
      ),
    ),
    h("span", { class: "row-album" }, t.album),
    h("span", { class: "row-time" }, duracao(t.duracao_ms)),
    h("div", { style: "display:flex;align-items:center;gap:8px;justify-content:flex-end" }, mais, check),
  );
  linha.addEventListener("click", alternar);
  return linha;
}

function renderFaixas() {
  el.faixas.replaceChildren(...estado.resultados.map(linhaFaixa));
  atualizarResumo();
}

function atualizarResumo() {
  const total = estado.resultados.length;
  const achadas = estado.resultados.filter((r) => r.candidatos.length).length;
  const faltando = total - achadas;
  el.resumo.textContent = `${plural(achadas, "encontrada", "encontradas")} de ${total}` +
    (faltando ? ` • ${plural(faltando, "não encontrada", "não encontradas")}` : "");
  atualizarBarra();
}

function selecionadas() {
  return estado.resultados.filter((r) => r.marcado && faixaEscolhida(r));
}

function atualizarBarra() {
  const n = selecionadas().length;
  el.btnAdicionar.disabled = !n || !estado.atual || estado.ocupado;
  if (estado.ocupado) return;
  if (!estado.atual) el.barStatus.textContent = "Escolha uma playlist";
  else if (!estado.resultados.length) el.barStatus.textContent = "Nada para adicionar ainda";
  else el.barStatus.replaceChildren(h("strong", {}, plural(n, "música", "músicas")), n === 1 ? " selecionada" : " selecionadas");
}

/* -------------------------------------------------------------- versões */

let popover = null;

function fecharVersoes() {
  if (!popover) return;
  popover.botao.setAttribute("aria-expanded", "false");
  popover.node.remove();
  popover = null;
}

function abrirVersoes(botao, r, i) {
  const jaAberto = popover?.botao === botao;
  fecharVersoes();
  if (jaAberto) return;

  const node = h("div", { class: "popover", role: "menu" },
    h("div", { class: "popover-title" }, r.candidatos.length > 1 ? "Escolha a versão certa" : "Única versão encontrada"),
    ...r.candidatos.map((t, idx) => h("button", {
      class: idx === r.escolhido ? "chosen" : "", role: "menuitemradio", "aria-checked": String(idx === r.escolhido),
      onclick: () => {
        r.escolhido = idx;
        r.marcado = true;
        fecharVersoes();
        el.faixas.children[i].replaceWith(linhaFaixa(r, i));
        atualizarResumo();
      },
    },
      capa(t.capa, "row-cover"),
      h("div", { class: "row-text" },
        h("div", { class: "row-title" }, t.nome),
        h("div", { class: "row-sub" }, `${t.artistas} • ${t.album}`),
      ),
    )),
  );
  if (faixaEscolhida(r)?.url) {
    node.append(h("a", { href: faixaEscolhida(r).url, target: "_blank", rel: "noopener",
      class: "popover-title", style: "display:block;text-transform:none;letter-spacing:0" }, "Ouvir no Spotify ↗"));
  }

  document.body.append(node);
  const rect = botao.getBoundingClientRect();
  const alto = node.offsetHeight;
  const top = rect.bottom + alto + 8 > window.innerHeight ? rect.top - alto - 4 : rect.bottom + 4;
  node.style.top = `${Math.max(8, top)}px`;
  node.style.left = `${Math.max(8, rect.right - node.offsetWidth)}px`;
  botao.setAttribute("aria-expanded", "true");
  popover = { node, botao };
}

/* ------------------------------------------------------------ adicionar */

async function adicionar() {
  const itens = selecionadas();
  if (!itens.length || !estado.atual || estado.ocupado) return;

  estado.ocupado = true;
  botaoCarregando(el.btnAdicionar, true, "Adicionando");
  el.btnBuscar.disabled = true;
  el.progress.hidden = false;
  const barra = el.progress.firstElementChild;
  barra.style.width = "10%";
  el.barStatus.textContent = `Enviando ${plural(itens.length, "música", "músicas")} para ${estado.atual.nome}...`;
  const anim = setInterval(() => {
    barra.style.width = `${Math.min(90, parseFloat(barra.style.width) + 8)}%`;
  }, 400);

  try {
    const res = await api("/api/adicionar", {
      playlist_id: estado.atual.id,
      uris: itens.map((r) => faixaEscolhida(r).uri),
      pular_duplicadas: el.pular.checked,
    });
    barra.style.width = "100%";

    const p = { ...estado.atual, ...res.playlist };
    const idx = estado.playlists.findIndex((x) => x.id === p.id);
    if (idx >= 0) estado.playlists[idx] = p;
    estado.atual = p;
    renderPlaylists();
    renderHero();

    let msg = res.adicionadas
      ? `${plural(res.adicionadas, "música adicionada", "músicas adicionadas")} a ${p.nome}`
      : "Nenhuma música nova para adicionar";
    if (res.duplicadas) msg += ` (${plural(res.duplicadas, "já estava", "já estavam")} lá)`;
    toast(msg);

    el.texto.value = "";
    estado.resultados = [];
    el.tracks.hidden = true;
    el.main.scrollTo({ top: 0, behavior: "smooth" });
  } catch (e) {
    toast(e.message, true);
  } finally {
    clearInterval(anim);
    setTimeout(() => { el.progress.hidden = true; barra.style.width = "0"; }, 600);
    estado.ocupado = false;
    botaoCarregando(el.btnAdicionar, false);
    atualizarContador();
    atualizarBarra();
  }
}

/* -------------------------------------------------------------- eventos */

function abrirMenu(abrir) {
  el.sidebar.classList.toggle("open", abrir);
}

el.filtro.addEventListener("input", renderPlaylists);
el.formLink.addEventListener("submit", abrirPorLink);
$("#btnNova").addEventListener("click", abrirDialogo);
$("#btnNovaVazio").addEventListener("click", abrirDialogo);
$("#formNova").addEventListener("submit", criarPlaylist);
$("#cancelarNova").addEventListener("click", () => el.dlg.close());
$("#btnMenu").addEventListener("click", () => abrirMenu(true));
el.scrim.addEventListener("click", () => abrirMenu(false));

el.texto.addEventListener("input", atualizarContador);
el.texto.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); buscar(); }
});
el.btnBuscar.addEventListener("click", buscar);
el.btnAdicionar.addEventListener("click", adicionar);

$("#btnTodas").addEventListener("click", () => {
  estado.resultados.forEach((r) => { if (r.candidatos.length) r.marcado = true; });
  renderFaixas();
});
$("#btnLimpar").addEventListener("click", () => {
  estado.resultados.forEach((r) => { r.marcado = false; });
  renderFaixas();
});

const btnUser = $("#btnUser"), userMenu = $("#userMenu");
btnUser.addEventListener("click", (e) => {
  e.stopPropagation();
  userMenu.hidden = !userMenu.hidden;
  btnUser.setAttribute("aria-expanded", String(!userMenu.hidden));
});

document.addEventListener("click", (e) => {
  if (!userMenu.hidden && !userMenu.contains(e.target)) {
    userMenu.hidden = true;
    btnUser.setAttribute("aria-expanded", "false");
  }
  if (popover && !popover.node.contains(e.target)) fecharVersoes();
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Escape") { fecharVersoes(); abrirMenu(false); userMenu.hidden = true; }
});
el.main.addEventListener("scroll", () => {
  fecharVersoes();
  el.topbar.classList.toggle("solid", el.main.scrollTop > 180);
}, { passive: true });
window.addEventListener("resize", fecharVersoes);

atualizarContador();
atualizarBarra();
carregarPlaylists();
