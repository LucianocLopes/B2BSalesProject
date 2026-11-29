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

    mostrar(raiz.getAttribute("data-aba-inicial") || (abas[0] && abas[0].getAttribute("data-aba")));
  };
})();
