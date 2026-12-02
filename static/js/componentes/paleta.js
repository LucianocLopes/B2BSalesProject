/*
 * Troca de paleta ao escolher no formulário da conta: aplica na hora, sem recarregar a página.
 * Marcação: <fieldset data-componente="paleta"> com os rádios name="paleta".
 */
(function () {
  "use strict";

  window.App.componentes.paleta = function (raiz) {
    raiz.addEventListener("change", function (evento) {
      if (evento.target && evento.target.name === "paleta") {
        document.documentElement.setAttribute("data-paleta", evento.target.value);
      }
    });
  };
})();
