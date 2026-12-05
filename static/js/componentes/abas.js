/*
 * Componente de abas. Uso:
 *   <div data-componente="abas" data-aba-inicial="escalas">
 *     <button role="tab" data-aba="regras" ...>
 *     <section data-painel="regras" role="tabpanel" ...>
 *
 * Se data-aba-inicial não existir, abre a primeira aba.
 */
(function () {
  "use strict";
  window.App.componentes.abas = function (raiz) {
    var abas = raiz.querySelectorAll('[role="tab"]');
    var paineis = raiz.querySelectorAll("[data-painel]");

    function mostrar(nome) {
      abas.forEach(function (b) {
        b.setAttribute("aria-selected", b.getAttribute("data-aba") === nome ? "true" : "false");
      });
      paineis.forEach(function (p) {
        p.hidden = p.getAttribute("data-painel") !== nome;
      });
    }

    abas.forEach(function (b) {
      b.addEventListener("click", function () { mostrar(b.getAttribute("data-aba")); });
    });

    // Botões dentro de um painel que levam a outra aba (ex.: "Alterar / incluir métrica").
    raiz.querySelectorAll("[data-aba-ir]").forEach(function (b) {
      b.addEventListener("click", function () { mostrar(b.getAttribute("data-aba-ir")); });
    });

    mostrar(raiz.getAttribute("data-aba-inicial") || (abas[0] && abas[0].getAttribute("data-aba")));
  };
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