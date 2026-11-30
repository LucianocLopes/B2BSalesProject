/*
 * Modal da métrica do dia: dois modos.
 *
 *  - visualizar (padrão): só a aba Prévia fica ativa; as demais abas ficam bloqueadas.
 *    Botões: Retornar e Alterar / incluir.
 *  - editar: a Prévia fica bloqueada e as abas de regras ficam liberadas.
 *    Botões: Cancelar e Salvar.
 *
 * Marcação esperada (ver stok/templates/stok/metrica_form.html):
 *   [data-componente="metrica"] com data-modo, data-aba-inicial e data-url-recarregar
 *   botões de aba com role="tab" e data-aba; painéis com data-painel
 *   [data-so-visualizar] e [data-so-editar] para os grupos de botões
 *   [data-entrar-edicao] e [data-cancelar-edicao] para trocar de modo
 */
(function () {
  "use strict";

  window.App.componentes.metrica = function (raiz) {
    var abas = raiz.querySelectorAll('[role="tab"]');
    var paineis = raiz.querySelectorAll("[data-painel]");
    var urlRecarregar = raiz.getAttribute("data-url-recarregar");

    function mostrar(nome) {
      abas.forEach(function (b) {
        b.setAttribute("aria-selected", b.getAttribute("data-aba") === nome ? "true" : "false");
      });
      paineis.forEach(function (p) {
        p.hidden = p.getAttribute("data-painel") !== nome;
      });
    }

    function aplicarModo(modo) {
      raiz.setAttribute("data-modo", modo);

      abas.forEach(function (b) {
        var nome = b.getAttribute("data-aba");
        var bloqueada = modo === "visualizar" ? nome !== "previa" : nome === "previa";
        b.disabled = bloqueada;
        b.setAttribute("aria-disabled", bloqueada ? "true" : "false");
        b.classList.toggle("aba-bloqueada", bloqueada);
      });

      raiz.querySelectorAll("[data-so-visualizar]").forEach(function (e) { e.hidden = modo !== "visualizar"; });
      raiz.querySelectorAll("[data-so-editar]").forEach(function (e) { e.hidden = modo !== "editar"; });

      if (modo === "visualizar") {
        mostrar("previa");
      } else {
        mostrar(raiz.getAttribute("data-aba-inicial") || "regras");
      }
    }

    // Clique em aba: ignora abas bloqueadas (o navegador já não dispara o clique em botões desabilitados).
    abas.forEach(function (b) {
      b.addEventListener("click", function () {
        if (!b.disabled) mostrar(b.getAttribute("data-aba"));
      });
    });

    raiz.addEventListener("click", function (evento) {
      if (evento.target.closest("[data-entrar-edicao]")) {
        evento.preventDefault();
        raiz.setAttribute("data-aba-inicial", "regras");
        aplicarModo("editar");
        return;
      }
      if (evento.target.closest("[data-cancelar-edicao]")) {
        evento.preventDefault();
        // Descarta o que não foi salvo: recarrega o formulário a partir do servidor.
        if (urlRecarregar && window.App.abrirModal) {
          window.App.abrirModal(urlRecarregar);
        } else {
          aplicarModo("visualizar");
        }
      }
    });

    aplicarModo(raiz.getAttribute("data-modo") || "visualizar");
  };
})();
