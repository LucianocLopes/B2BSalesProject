/*
 * Núcleo de interação do B2B Sales.
 *
 *  - Overlay de processamento: escurece a tela, mostra o ícone de carregamento e bloqueia
 *    cliques até a ação terminar (requisições AJAX e envio de formulários).
 *  - requisicao(): fetch com CSRF, overlay e tratamento de erro. Ações que não trocam o HTML.
 *  - Modal: carrega formulários em fragmento (data-open-modal) e envia por AJAX.
 *  - Delegação de eventos por atributos data-*, sem handlers inline (onclick etc.).
 *  - inicializar(raiz): ativa os componentes registrados em App.componentes
 *    (abas, calculadora). Chamado ao carregar a página e sempre que um fragmento entra no modal.
 */
(function () {
  "use strict";

  var pendentes = 0;
  var componentes = {};

  // ---------- Overlay de processamento ----------

  function overlay() { return document.getElementById("overlay-processando"); }

  function mostrarProcessando(texto) {
    pendentes += 1;
    var o = overlay();
    if (o) {
      var rotulo = o.querySelector("#overlay-texto");
      if (rotulo) rotulo.textContent = texto || "Processando…";
      o.classList.remove("hidden");
      o.classList.add("flex");
      o.setAttribute("aria-hidden", "false");
    }
    document.body.setAttribute("aria-busy", "true");
  }

  function ocultarProcessando(forcar) {
    pendentes = forcar ? 0 : Math.max(0, pendentes - 1);
    if (pendentes > 0) return;
    var o = overlay();
    if (o) {
      o.classList.add("hidden");
      o.classList.remove("flex");
      o.setAttribute("aria-hidden", "true");
    }
    document.body.removeAttribute("aria-busy");
  }

  // ---------- Avisos (toasts) ----------

  function aviso(texto, tipo) {
    var area = document.getElementById("avisos");
    if (!area) return;
    var cor = tipo === "erro" ? "bg-rose-600" : "bg-emerald-600";
    var item = document.createElement("div");
    item.className = "aviso-item pointer-events-auto flex items-center gap-3 rounded-lg px-4 py-3 text-sm font-semibold text-white shadow-lg " + cor;
    var msg = document.createElement("span");
    msg.textContent = texto;
    var fechar = document.createElement("button");
    fechar.type = "button";
    fechar.setAttribute("data-remover", "");
    fechar.setAttribute("aria-label", "Fechar aviso");
    fechar.className = "opacity-80 hover:opacity-100";
    fechar.textContent = "✕";
    item.appendChild(msg);
    item.appendChild(fechar);
    area.appendChild(item);
    setTimeout(function () { item.remove(); }, 5000);
  }

  // ---------- Requisições AJAX ----------

  function csrf() {
    var campo = document.querySelector("[name=csrfmiddlewaretoken]");
    return campo ? campo.value : "";
  }

  function mensagemDeErro(texto) {
    try {
      var dados = JSON.parse(texto);
      if (dados && dados.erro) return dados.erro;
    } catch (e) { /* não é JSON */ }
    return "Não foi possível concluir a operação. Tente novamente.";
  }

  /*
   * Faz a requisição com overlay ligado. Resolve com { ok, status, url, texto }.
   * Não lança erro para respostas HTTP de erro: quem chama decide como mostrar.
   * Lança erro apenas se a conexão falhar.
   */
  async function requisicao(url, opcoes) {
    var o = Object.assign({ metodo: "POST", corpo: null, texto: "Processando…", overlay: true }, opcoes || {});
    var cabecalhos = { "X-CSRFToken": csrf(), "X-Requested-With": "XMLHttpRequest" };
    var corpo = null;
    if (o.corpo instanceof FormData) {
      corpo = o.corpo;
    } else if (o.corpo !== null && o.corpo !== undefined) {
      cabecalhos["Content-Type"] = "application/json";
      corpo = JSON.stringify(o.corpo);
    }
    if (o.overlay) mostrarProcessando(o.texto);
    try {
      var r = await fetch(url, { method: o.metodo, credentials: "same-origin", headers: cabecalhos, body: corpo });
      var texto = await r.text();
      return { ok: r.ok, status: r.status, url: r.url, texto: texto };
    } finally {
      if (o.overlay) ocultarProcessando();
    }
  }

  // ---------- Modal ----------

  var SPINNER = '<div class="flex items-center justify-center py-8 text-xs text-indigo-300 gap-2">' +
    '<svg class="w-4 h-4 animate-spin text-indigo-400" fill="none" viewBox="0 0 24 24">' +
    '<circle class="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" stroke-width="4"></circle>' +
    '<path class="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8v8H4z"></path></svg>' +
    'Carregando formulário…</div>';

  function modal() { return document.getElementById("app-modal"); }
  function modalConteudo() { return document.getElementById("app-modal-content"); }

  function renderizarNoModal(html) {
    var conteudo = modalConteudo();
    if (!conteudo) return;
    var doc = new DOMParser().parseFromString(html, "text/html");
    // Insere o próprio bloco (com seus data-*), não só o interior: os componentes dependem dos atributos da raiz.
    var bloco = doc.getElementById("modal-form-wrapper");
    if (!bloco) {
      // Resposta sem o bloco do modal (página inteira ou redirecionamento): não exibir o layout dentro do modal.
      conteudo.innerHTML = '<div class="space-y-4"><p class="text-xs text-rose-300">Não foi possível exibir o conteúdo aqui. Tente novamente.</p>' +
        '<button type="button" data-fechar-modal class="px-3 py-1.5 text-xs bg-indigo-800 rounded-lg">Fechar</button></div>';
      return;
    }
    conteudo.innerHTML = bloco.outerHTML;
    inicializar(conteudo);
  }

  function abrirModal(url) {
    var m = modal();
    var conteudo = modalConteudo();
    if (!m || !conteudo) return;
    m.classList.remove("hidden");
    m.classList.add("flex");
    document.body.classList.add("overflow-hidden");
    conteudo.innerHTML = SPINNER;
    // Carregar o formulário usa o spinner do próprio modal; o overlay fica reservado às ações.
    requisicao(url, { metodo: "GET", overlay: false })
      .then(function (r) { renderizarNoModal(r.texto); })
      .catch(function () {
        conteudo.innerHTML = '<div class="space-y-4"><p class="text-xs text-rose-400">Erro ao carregar o formulário.</p>' +
          '<button type="button" data-fechar-modal class="px-3 py-1.5 text-xs bg-indigo-800 rounded-lg">Fechar</button></div>';
      });
  }

  function fecharModal() {
    var m = modal();
    if (!m) return;
    m.classList.add("hidden");
    m.classList.remove("flex");
    document.body.classList.remove("overflow-hidden");
  }

  function modalAberto() {
    var m = modal();
    return !!m && !m.classList.contains("hidden");
  }

  // Envio de formulário dentro do modal: se a resposta ainda tiver o formulário, há erro e
  // ele é reexibido; senão a página foi redirecionada e trocamos o conteúdo principal.
  async function enviarFormularioDoModal(form, acionado) {
    var botao = acionado || form.querySelector('[type="submit"]');
    var textoOriginal = botao ? botao.textContent : "";
    var texto = (botao && botao.getAttribute("data-texto")) || "Salvando…";
    // O botão acionado pode trocar o destino (formaction), ex.: "Analisar laudo com IA".
    var destino = (botao && (botao.getAttribute("data-enviar-para") || botao.getAttribute("formaction")))
      || form.action || window.location.href;
    if (botao) { botao.disabled = true; botao.textContent = texto; }
    try {
      var r = await requisicao(destino, {
        metodo: (form.method || "POST").toUpperCase(),
        corpo: new FormData(form),
        texto: texto
      });
      var doc = new DOMParser().parseFromString(r.texto, "text/html");
      if (doc.getElementById("modal-form-wrapper")) {
        renderizarNoModal(r.texto);
        return;
      }
      var novoMain = doc.querySelector("main");
      var mainAtual = document.querySelector("main");
      if (novoMain && mainAtual) {
        mainAtual.innerHTML = novoMain.innerHTML;
        inicializar(mainAtual);
      }
      fecharModal();
      if (r.url) window.history.replaceState({}, "", r.url);
    } catch (erro) {
      aviso("Erro de conexão ao salvar. Tente novamente.", "erro");
      if (botao) { botao.disabled = false; botao.textContent = textoOriginal; }
    }
  }

  // ---------- Menu lateral (recolher / expandir) ----------

  function iniciarMenuLateral() {
    var lateral = document.getElementById("sidebar");
    var botao = document.getElementById("toggle-sidebar");
    var chave = "stok_sidebar_collapsed";
    if (!lateral || !botao) return;
    if (localStorage.getItem(chave) === "1") lateral.classList.add("is-collapsed");
    botao.addEventListener("click", function () {
      lateral.classList.toggle("is-collapsed");
      localStorage.setItem(chave, lateral.classList.contains("is-collapsed") ? "1" : "0");
    });
  }

  // ---------- Componentes ----------

  function inicializar(raiz) {
    var base = raiz || document;
    var alvos = base.querySelectorAll("[data-componente]");
    for (var i = 0; i < alvos.length; i++) {
      var nome = alvos[i].getAttribute("data-componente");
      if (componentes[nome] && !alvos[i].dataset.iniciado) {
        alvos[i].dataset.iniciado = "1";
        componentes[nome](alvos[i]);
      }
    }
  }

  // ---------- Delegação de eventos (sem handlers inline) ----------

  document.addEventListener("click", function (evento) {
    var alvo = evento.target;

    var envio = alvo.closest && alvo.closest("[data-enviar-para]");
    if (envio && envio.closest("#app-modal-content")) {
      evento.preventDefault();
      var formulario = envio.form || envio.closest("form");
      if (formulario) enviarFormularioDoModal(formulario, envio);
      return;
    }

    var abrir = alvo.closest("[data-open-modal]");
    if (abrir && !(evento.ctrlKey || evento.metaKey || evento.shiftKey)) {
      evento.preventDefault();
      abrirModal(abrir.getAttribute("href") || abrir.getAttribute("data-open-modal"));
      return;
    }

    if (alvo.closest("[data-fechar-modal]")) {
      evento.preventDefault();
      if (modalAberto()) { fecharModal(); } else { window.history.back(); }
      return;
    }

    var remover = alvo.closest("[data-remover]");
    if (remover) {
      var item = remover.closest(".aviso-item") || remover.parentElement;
      if (item) item.remove();
      return;
    }

    var adicionar = alvo.closest("[data-add-formset]");
    if (adicionar) {
      evento.preventDefault();
      adicionarLinhaFormset(adicionar.getAttribute("data-add-formset"));
    }
  });

  document.addEventListener("change", function (evento) {
    var alvo = evento.target;
    if (alvo.hasAttribute && alvo.hasAttribute("data-submit-on-change") && alvo.form) {
      alvo.form.requestSubmit();
    }
  });

  document.addEventListener("submit", function (evento) {
    var form = evento.target;
    if (form.hasAttribute("data-sem-overlay")) return;
    var noModal = form.closest("#app-modal-content");
    if (noModal) {
      evento.preventDefault();
      enviarFormularioDoModal(form, evento.submitter);
      return;
    }
    // Envio comum: a página vai mudar; o overlay fica até a nova página carregar.
    mostrarProcessando(form.getAttribute("data-texto") || "Processando…");
  }, true);

  function adicionarLinhaFormset(prefixo) {
    var total = document.getElementById("id_" + prefixo + "-TOTAL_FORMS");
    var tbody = document.getElementById("tbody-" + prefixo);
    var modelo = document.getElementById("empty-" + prefixo);
    if (!total || !tbody || !modelo) return;
    var indice = parseInt(total.value, 10);
    tbody.insertAdjacentHTML("beforeend", modelo.innerHTML.replace(/__prefix__/g, indice));
    total.value = indice + 1;
  }

  // Ao voltar pelo histórico, nenhum overlay pode ficar preso na tela.
  window.addEventListener("pageshow", function () { ocultarProcessando(true); });

  document.addEventListener("DOMContentLoaded", function () {
    ocultarProcessando(true);
    iniciarMenuLateral();
    inicializar(document);
  });

  // API pública para outros scripts e componentes.
  window.App = {
    componentes: componentes,
    requisicao: requisicao,
    mostrarProcessando: mostrarProcessando,
    ocultarProcessando: ocultarProcessando,
    aviso: aviso,
    abrirModal: abrirModal,
    fecharModal: fecharModal,
    inicializar: inicializar
  };
  window.fecharModal = fecharModal;
})();

(() => {
  function ativarAbaContainer(container, targetId) {
    if (!container || !targetId) return;

    const tabs = container.querySelectorAll('[role="tab"]');
    const panels = container.querySelectorAll('[role="tabpanel"]');

    tabs.forEach((tab) => {
      const ativa = tab.dataset.tabTarget === targetId;
      tab.setAttribute('aria-selected', ativa ? 'true' : 'false');
      tab.classList.toggle('bg-paleta-600', ativa);
      tab.classList.toggle('text-white', ativa);
      tab.classList.toggle('font-semibold', ativa);
      tab.classList.toggle('shadow-sm', ativa);
      tab.classList.toggle('text-paleta-300', !ativa);
      tab.classList.toggle('font-medium', !ativa);
    });

    panels.forEach((panel) => {
      const ativa = panel.id === targetId;
      panel.classList.toggle('hidden', !ativa);
      panel.classList.toggle('grid', ativa);
    });
  }

  function focarPrimeiraAbaComErro(root = document) {
    root.querySelectorAll('[data-tabs]').forEach((container) => {
      const primeiroErro = container.querySelector('[data-campo-erro]');
      if (!primeiroErro) return;
      const painelErro = primeiroErro.closest('[role="tabpanel"]');
      if (painelErro) ativarAbaContainer(container, painelErro.id);
    });
  }

  document.addEventListener('click', (event) => {
    const tab = event.target.closest('[data-tabs] [role="tab"]');
    if (tab) {
      const container = tab.closest('[data-tabs]');
      ativarAbaContainer(container, tab.dataset.tabTarget);
      return;
    }

    if (event.target.closest('[data-fechar-modal]')) {
      fecharModalGlobal();
    }
  });

  function abrirModalGlobal() {
    const modal = document.getElementById('app-modal');
    if (!modal) return;
    modal.classList.remove('hidden');
    modal.classList.add('flex');
  }

  function fecharModalGlobal() {
    const modal = document.getElementById('app-modal');
    const content = document.getElementById('app-modal-content');
    if (!modal) return;
    modal.classList.add('hidden');
    modal.classList.remove('flex');
    if (content) content.innerHTML = '';
  }

  window.CRMModalTabs = {
    abrir: abrirModalGlobal,
    fechar: fecharModalGlobal,
    focarErro: focarPrimeiraAbaComErro,
  };

  document.addEventListener('DOMContentLoaded', () => focarPrimeiraAbaComErro());
})();

document.addEventListener('click', async (event) => {
  const gatilho = event.target.closest('[data-abrir-modal]');
  if (!gatilho) return;
  event.preventDefault();

  const url = gatilho.dataset.abrirModal || gatilho.getAttribute('href');
  const content = document.getElementById('app-modal-content');
  if (!url || !content) return;

  window.CRMModalTabs.abrir();
  content.innerHTML = '<div class="py-8 text-center text-xs text-paleta-300">Carregando formulário...</div>';

  const resp = await fetch(url, { headers: { 'X-Requested-With': 'XMLHttpRequest' } });
  content.innerHTML = await resp.text();
  window.CRMModalTabs.focarErro(content);
});

document.addEventListener('submit', async (event) => {
  const form = event.target.closest('#app-modal [data-modal-form]');
  if (!form) return;
  event.preventDefault();

  const content = document.getElementById('app-modal-content');
  const resp = await fetch(form.action, {
    method: form.method || 'POST',
    body: new FormData(form),
    headers: { 'X-Requested-With': 'XMLHttpRequest' },
  });

  const contentType = resp.headers.get('content-type') || '';
  if (contentType.includes('application/json')) {
    const data = await resp.json();
    if (data.ok) {
      window.CRMModalTabs.fechar();
      if (data.redirect_url) window.location.href = data.redirect_url;
      else window.location.reload();
      return;
    }
  }

  if (content) {
    content.innerHTML = await resp.text();
    window.CRMModalTabs.focarErro(content);
  }
});