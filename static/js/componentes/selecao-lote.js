/*
 * Seleção de veículos para lote e proposta. A seleção fica guardada no navegador (sessionStorage),
 * então sobrevive à troca de página, aos filtros e à paginação. Ao enviar, todos os selecionados
 * são incluídos no formulário, mesmo os que não estão na tela.
 *
 * Uso (no formulário da listagem):
 *   <form data-componente="selecao-lote">
 *     <input type="checkbox" data-selecao-id="12" value="12">
 *     <span id="selecao-contador"></span>
 *     <button type="button" data-limpar-selecao>Limpar seleção</button>
 */
(function () {
  "use strict";
  var CHAVE = "stok_selecao_lote";

  function ler() {
    try {
      return new Set((JSON.parse(sessionStorage.getItem(CHAVE)) || []).map(String));
    } catch (e) {
      return new Set();
    }
  }

  function gravar(conjunto) {
    sessionStorage.setItem(CHAVE, JSON.stringify(Array.from(conjunto)));
  }

  window.App.componentes["selecao-lote"] = function (form) {
    var caixas = form.querySelectorAll("input[data-selecao-id]");
    var contador = document.getElementById("selecao-contador");
    var selecionados = ler();

    function atualizarContador() {
      if (!contador) return;
      contador.textContent = selecionados.size
        ? selecionados.size + " veículo(s) selecionado(s) em todas as páginas"
        : "Marque veículos para formar um lote ou montar uma proposta.";
    }

    caixas.forEach(function (caixa) {
      caixa.checked = selecionados.has(String(caixa.value));
      caixa.addEventListener("change", function () {
        if (caixa.checked) selecionados.add(String(caixa.value));
        else selecionados.delete(String(caixa.value));
        gravar(selecionados);
        atualizarContador();
      });
    });

    // Inclui todos os selecionados no envio (não só os visíveis na página).
    form.addEventListener("submit", function () {
      form.querySelectorAll("input[data-ids-injetados]").forEach(function (e) { e.remove(); });
      selecionados.forEach(function (id) {
        var campo = document.createElement("input");
        campo.type = "hidden";
        campo.name = "ids";
        campo.value = id;
        campo.setAttribute("data-ids-injetados", "");
        form.appendChild(campo);
      });
    });

    var limpar = form.querySelector("[data-limpar-selecao]");
    if (limpar) {
      limpar.addEventListener("click", function () {
        selecionados.clear();
        gravar(selecionados);
        caixas.forEach(function (c) { c.checked = false; });
        atualizarContador();
      });
    }

    atualizarContador();
  };
})();
