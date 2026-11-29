/*
 * Calculadora de desconto individual. Uso:
 *   <div data-componente="calculadora" data-preco-base="78000.00" data-limite-max="3.00">
 *     <input id="calc-desconto"> <span id="calc-valor-desconto"> <span id="calc-preco-final">
 *     <p id="calc-aviso" class="hidden">
 */
(function () {
  "use strict";
  window.App.componentes.calculadora = function (raiz) {
    var precoBase = parseFloat(raiz.getAttribute("data-preco-base")) || 0;
    var limiteMax = parseFloat(raiz.getAttribute("data-limite-max")) || 100;
    var entrada = raiz.querySelector("#calc-desconto");
    var elDesconto = raiz.querySelector("#calc-valor-desconto");
    var elPrecoFinal = raiz.querySelector("#calc-preco-final");
    var elAviso = raiz.querySelector("#calc-aviso");
    if (!entrada || !elDesconto || !elPrecoFinal || !elAviso) return;

    var brl = function (n) { return Number(n).toLocaleString("pt-BR", { style: "currency", currency: "BRL" }); };

    function recalcular() {
      var bruto = (entrada.value || "0").replace(/\./g, "").replace(",", ".");
      var pct = parseFloat(bruto);
      if (isNaN(pct) || pct < 0) pct = 0;

      if (pct > limiteMax) {
        elAviso.textContent = "Atenção: o desconto máximo permitido para este veículo é " +
          limiteMax.toLocaleString("pt-BR", { minimumFractionDigits: 2 }) + "%.";
        elAviso.classList.remove("hidden");
        entrada.classList.add("border-rose-500");
        entrada.classList.remove("border-indigo-600");
      } else {
        elAviso.classList.add("hidden");
        entrada.classList.remove("border-rose-500");
        entrada.classList.add("border-indigo-600");
      }

      var valorDesconto = precoBase * (pct / 100);
      elDesconto.textContent = "- " + brl(valorDesconto);
      elPrecoFinal.textContent = brl(Math.max(0, precoBase - valorDesconto));
    }

    entrada.addEventListener("input", recalcular);
    entrada.focus();
    entrada.select();
    recalcular();
  };
})();
