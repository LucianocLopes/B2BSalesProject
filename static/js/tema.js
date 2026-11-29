/*
 * Aplica o tema (claro, escuro ou seguir o aparelho) antes da pintura da página.
 * Carregado de forma síncrona no <head>, para não haver troca visível de cores.
 * O valor vem do atributo data-tema da tag <html>, definido pelo servidor.
 */
(function () {
  "use strict";
  var raiz = document.documentElement;
  var tema = raiz.getAttribute("data-tema") || "sistema";
  var escuro = tema === "escuro" ||
    (tema === "sistema" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  raiz.classList.toggle("dark", escuro);
})();
