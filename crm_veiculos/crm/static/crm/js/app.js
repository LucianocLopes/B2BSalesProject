/*
 * Camada de interação do CRM:
 *  - overlay de processamento (escurece a tela e bloqueia ações enquanto uma operação roda);
 *  - AJAX para formulários e botões (data-ajax / data-acao), sem recarregar a página;
 *  - download de arquivos (data-download) via fetch;
 *  - alternância de tema salva nas preferências do usuário.
 */
(function () {
  "use strict";

  let pendentes = 0;

  function overlay() { return document.getElementById("overlay-processando"); }

  function mostrar(texto) {
    pendentes += 1;
    const o = overlay();
    if (o) {
      o.querySelector("#overlay-texto").textContent = texto || "Processando…";
      o.classList.remove("hidden");
      o.classList.add("flex");
      o.setAttribute("aria-hidden", "false");
    }
    document.body.setAttribute("aria-busy", "true");
  }

  function ocultar(forcar) {
    pendentes = forcar ? 0 : Math.max(0, pendentes - 1);
    if (pendentes > 0) return;
    const o = overlay();
    if (o) {
      o.classList.add("hidden");
      o.classList.remove("flex");
      o.setAttribute("aria-hidden", "true");
    }
    document.body.removeAttribute("aria-busy");
  }

  function csrf() {
    const campo = document.querySelector("[name=csrfmiddlewaretoken]");
    return campo ? campo.value : "";
  }

  function aviso(texto, tipo) {
    const area = document.getElementById("avisos");
    if (!area) return;
    const cor = tipo === "erro" ? "bg-red-600" : "bg-emerald-600";
    const item = document.createElement("div");
    item.className = "pointer-events-auto rounded-lg px-4 py-3 text-sm font-semibold text-white shadow-lg " + cor;
    item.textContent = texto;
    area.appendChild(item);
    setTimeout(() => item.remove(), 4000);
  }

  function icones(raiz) {
    if (window.lucide) window.lucide.createIcons({ attrs: {}, nameAttr: "data-lucide", root: raiz || document });
  }

  // Requisição assíncrona com overlay. Retorna JSON, texto (HTML) ou Blob.
  async function requisicao(url, opcoes) {
    const o = Object.assign({ metodo: "POST", corpo: null, texto: "Processando…", resposta: "auto" }, opcoes || {});
    mostrar(o.texto);
    try {
      const cabecalhos = { "X-CSRFToken": csrf(), "Accept": "application/json, text/html" };
      let corpo;
      if (o.corpo instanceof FormData) {
        corpo = o.corpo;
      } else if (o.corpo !== null) {
        cabecalhos["Content-Type"] = "application/json";
        corpo = JSON.stringify(o.corpo);
      }
      const r = await fetch(url, { method: o.metodo, credentials: "same-origin", headers: cabecalhos, body: corpo });
      if (!r.ok) {
        let msg = "Não foi possível concluir a operação.";
        try { const d = await r.json(); if (d && d.erro) msg = d.erro; } catch (e) { /* sem JSON */ }
        throw new Error(msg);
      }
      if (o.resposta === "blob") return await r.blob();
      const tipo = r.headers.get("content-type") || "";
      return tipo.includes("application/json") ? r.json() : r.text();
    } finally {
      ocultar();
    }
  }

  // Formulário enviado por AJAX: substitui o conteúdo de data-alvo, ou segue data-redirect.
  async function enviarFormulario(form) {
    try {
      const resultado = await requisicao(form.action || window.location.href, {
        corpo: new FormData(form), texto: form.dataset.texto || "Salvando…"
      });
      if (resultado && resultado.redirect) { window.location.href = resultado.redirect; return; }
      if (resultado && resultado.mensagem) aviso(resultado.mensagem, "ok");
      const alvo = form.dataset.alvo ? document.querySelector(form.dataset.alvo) : null;
      if (alvo && typeof resultado === "string") { alvo.innerHTML = resultado; icones(alvo); }
      if (form.dataset.recarregar !== undefined) window.location.reload();
    } catch (erro) {
      aviso(erro.message, "erro");
    }
  }

  // Botões com data-acao: chamam uma URL sem sair da página.
  async function executarAcao(botao) {
    const url = botao.dataset.acao;
    try {
      const resultado = await requisicao(url, {
        metodo: botao.dataset.metodo || "POST",
        corpo: botao.dataset.corpo ? JSON.parse(botao.dataset.corpo) : null,
        texto: botao.dataset.texto || "Processando…"
      });
      if (resultado && resultado.redirect) { window.location.href = resultado.redirect; return; }
      if (resultado && resultado.mensagem) aviso(resultado.mensagem, "ok");
      if (botao.dataset.recarregar !== undefined) window.location.reload();
    } catch (erro) {
      aviso(erro.message, "erro");
    }
  }

  // Download de arquivo (PDF) com overlay enquanto o servidor gera o arquivo.
  async function baixar(link) {
    try {
      const blob = await requisicao(link.href, {
        metodo: "GET", resposta: "blob", texto: link.dataset.texto || "Gerando arquivo…"
      });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = link.dataset.nome || "arquivo";
      document.body.appendChild(a);
      a.click();
      a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 10000);
    } catch (erro) {
      aviso(erro.message, "erro");
    }
  }

  // Tema: troca na hora e salva nas preferências do usuário.
  async function alternarTema(botao) {
    const escuro = !document.documentElement.classList.contains("dark");
    document.documentElement.classList.toggle("dark", escuro);
    const novo = escuro ? "escuro" : "claro";
    try {
      await requisicao(botao.dataset.url || "/configuracoes/preferencias/", {
        corpo: { tema: novo }, texto: "Salvando tema…"
      });
    } catch (erro) {
      aviso(erro.message, "erro");
    }
  }

  document.addEventListener("submit", function (evento) {
    const form = evento.target;
    if (form.dataset.semOverlay !== undefined) return;
    if (form.dataset.ajax !== undefined) {
      evento.preventDefault();
      enviarFormulario(form);
      return;
    }
    // Envio comum: a página vai mudar, então o overlay fica até a nova página carregar.
    mostrar(form.dataset.texto || "Processando…");
  }, true);

  document.addEventListener("click", function (evento) {
    const alvo = evento.target.closest("[data-acao], [data-download], [data-tema-toggle]");
    if (!alvo) return;
    if (alvo.hasAttribute("data-tema-toggle")) { evento.preventDefault(); alternarTema(alvo); return; }
    if (alvo.hasAttribute("data-download")) { evento.preventDefault(); baixar(alvo); return; }
    if (alvo.hasAttribute("data-acao")) { evento.preventDefault(); executarAcao(alvo); }
  });

  // Ao voltar pelo histórico do navegador, nenhum overlay pode ficar preso na tela.
  window.addEventListener("pageshow", function () { ocultar(true); });

  document.addEventListener("DOMContentLoaded", function () { icones(document); ocultar(true); });

  window.App = { requisicao: requisicao, mostrar: mostrar, ocultar: ocultar, aviso: aviso, icones: icones };
})();
