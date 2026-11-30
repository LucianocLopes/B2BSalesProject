/*
 * Aplica as sugestões da IA no formulário da avaliação. Só preenche os campos:
 * quem salva é o avaliador (botão Salvar). Marcação esperada:
 *   [data-componente="parecer-laudo"] com um botão [data-aplicar-sugestoes],
 *   um elemento [data-status-sugestoes] e o JSON das sugestões em #sugestoes-laudo.
 * Os campos da avaliação têm aria-label "Aspecto de {item}" e "Observações de {item}".
 */
(function () {
  "use strict";

  window.App.componentes["parecer-laudo"] = function (raiz) {
    var botao = raiz.querySelector("[data-aplicar-sugestoes]");
    var status = raiz.querySelector("[data-status-sugestoes]");
    if (!botao) return;

    function lerSugestoes() {
      var fonte = document.getElementById("sugestoes-laudo");
      try { return JSON.parse(fonte ? fonte.textContent : "[]") || []; } catch (e) { return []; }
    }

    function campo(seletor, rotulo) {
      var todos = document.querySelectorAll(seletor);
      for (var i = 0; i < todos.length; i++) {
        if (todos[i].getAttribute("aria-label") === rotulo) return todos[i];
      }
      return null;
    }

    botao.addEventListener("click", function () {
      var sugestoes = lerSugestoes();
      var aplicadas = 0;
      sugestoes.forEach(function (s) {
        var aspecto = campo("select", "Aspecto de " + s.item);
        var obs = campo("input", "Observações de " + s.item);
        if (aspecto) { aspecto.value = s.estado; aspecto.dispatchEvent(new Event("change", { bubbles: true })); aplicadas++; }
        if (obs && s.observacao) { obs.value = s.observacao; }
      });
      if (status) {
        status.textContent = aplicadas
          ? aplicadas + " item(ns) preenchido(s). Revise os valores e clique em Salvar."
          : "Nenhuma sugestão pôde ser aplicada.";
      }
    });
  };
})();
