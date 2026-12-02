from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase

from crm.forms import (AtendimentoForm, DecisorForm, EmpresaForm, EscalaForm, FaixaForm, ImportForm, InteracaoForm,
                       MetricaForm, VisitaForm)
from crm.models import Decisor
from .factories import criar_empresa, criar_roteiro


class EmpresaFormTests(TestCase):
    def test_valido_com_dados_minimos(self):
        self.assertTrue(EmpresaForm({"razao_social": "X Ltda", "ativo": "on"}).is_valid())

    def test_razao_social_obrigatoria(self):
        f = EmpresaForm({"nome_fantasia": "X"})
        self.assertFalse(f.is_valid())
        self.assertIn("razao_social", f.errors)

    def test_email_invalido(self):
        f = EmpresaForm({"razao_social": "X", "email": "nao-e-email"})
        self.assertIn("email", f.errors)

    def test_uf_maximo_2_caracteres(self):
        self.assertIn("uf", EmpresaForm({"razao_social": "X", "uf": "SPP"}).errors)

    def test_tipo_negocio_so_aceita_opcoes_validas(self):
        self.assertIn("tipo_negocio", EmpresaForm({"razao_social": "X", "tipo_negocio": "padaria"}).errors)
        self.assertTrue(EmpresaForm({"razao_social": "X", "tipo_negocio": "oficina"}).is_valid())

    def test_tipo_negocio_e_opcional(self):
        self.assertNotIn("tipo_negocio", EmpresaForm({"razao_social": "X"}).errors)

    def test_nao_expoe_criado_em(self):
        self.assertNotIn("criado_em", EmpresaForm().fields)


class DecisorFormTests(TestCase):
    def test_nome_obrigatorio_e_empresa_fora_do_form(self):
        self.assertNotIn("empresa", DecisorForm().fields)
        self.assertIn("nome", DecisorForm({"cargo": "x"}).errors)
        self.assertTrue(DecisorForm({"nome": "Ana"}).is_valid())


class InteracaoVisitaFormTests(TestCase):
    def setUp(self):
        self.e = criar_empresa()
        self.outra = criar_empresa(razao_social="Outra")
        self.meu = Decisor.objects.create(empresa=self.e, nome="Meu")
        self.alheio = Decisor.objects.create(empresa=self.outra, nome="Alheio")

    def test_decisor_limitado_a_empresa(self):
        f = InteracaoForm(empresa=self.e)
        self.assertEqual(list(f.fields["decisor"].queryset), [self.meu])
        self.assertEqual(list(VisitaForm(empresa=self.e).fields["decisor"].queryset), [self.meu])

    def test_rejeita_decisor_de_outra_empresa(self):
        f = InteracaoForm({"tipo": "ligacao", "resumo": "x", "decisor": self.alheio.pk}, empresa=self.e)
        self.assertIn("decisor", f.errors)

    def test_resumo_obrigatorio_e_proximo_contato_opcional(self):
        self.assertIn("resumo", InteracaoForm({"tipo": "ligacao"}, empresa=self.e).errors)
        self.assertTrue(InteracaoForm({"tipo": "ligacao", "resumo": "x"}, empresa=self.e).is_valid())

    def test_visita_so_exige_data(self):
        self.assertTrue(VisitaForm({"data": "2026-11-20"}, empresa=self.e).is_valid())
        self.assertIn("data", VisitaForm({}, empresa=self.e).errors)

    def test_visita_tem_campos_de_levantamento(self):
        for campo in ("espaco_fisico", "veiculos_observados", "referencias", "necessidades"):
            self.assertIn(campo, VisitaForm(empresa=self.e).fields)


class MetricaFormsTests(TestCase):
    BASE = {"limite_tp": "30", "desconto_tp_curto": "3", "desconto_tp_longo": "3"}

    def test_metrica_valida(self):
        f = MetricaForm(self.BASE)
        self.assertTrue(f.is_valid(), f.errors)
        self.assertFalse(f.cleaned_data["escalonado_para_todos"])

    def test_metrica_com_escalonamento_para_todos(self):
        f = MetricaForm({**self.BASE, "escalonado_para_todos": "on", "desconto_tp_curto": "2.5"})
        self.assertTrue(f.is_valid())
        self.assertTrue(f.cleaned_data["escalonado_para_todos"])

    def test_metrica_nao_expoe_a_data(self):
        self.assertNotIn("data", MetricaForm().fields)

    def test_percentual_invalido(self):
        for campo in ("desconto_tp_curto", "desconto_tp_longo"):
            for valor in ("-1", "101", "abc", ""):
                self.assertIn(campo, MetricaForm({**self.BASE, campo: valor}).errors, (campo, valor))

    def test_limite_tp_obrigatorio(self):
        self.assertIn("limite_tp", MetricaForm({**self.BASE, "limite_tp": ""}).errors)

    def test_escala(self):
        self.assertTrue(EscalaForm({"qtd_minima": "2", "acrescimo": "1"}).is_valid())
        self.assertIn("qtd_minima", EscalaForm({"qtd_minima": "0", "acrescimo": "1"}).errors)
        self.assertIn("acrescimo", EscalaForm({"qtd_minima": "2", "acrescimo": "150"}).errors)

    def test_faixa(self):
        ok = {"tp_min": "45", "tp_max": "60", "acrescimo": "1", "entra_no_escalonamento": "on"}
        self.assertTrue(FaixaForm(ok).is_valid())
        self.assertTrue(FaixaForm({**ok, "tp_max": ""}).is_valid())  # sem limite
        self.assertFalse(FaixaForm({**ok, "tp_max": "30"}).is_valid())  # final menor que inicial


class ImportFormTests(TestCase):
    def test_import_form_exige_arquivo(self):
        self.assertFalse(ImportForm({}, {}).is_valid())
        arq = SimpleUploadedFile("e.csv", b"Placa;Modelo;Valor Chamada\n")
        f = ImportForm({}, {"arquivo": arq})
        self.assertTrue(f.is_valid())
        self.assertFalse(f.cleaned_data["substituir"])


class AtendimentoFormTests(TestCase):
    def setUp(self):
        self.e = criar_empresa()
        self.d = Decisor.objects.create(empresa=self.e, nome="Ana")
        Decisor.objects.create(empresa=criar_empresa(razao_social="Outra"), nome="Alheio")
        self.r = criar_roteiro(perguntas=[("sim_nao", "Decide a compra?", "", True),
                                          ("opcoes", "Prazo", "Imediato\nSem previsão", False),
                                          ("texto", "Detalhes", "", False)])
        self.p1, self.p2, self.p3 = list(self.r.perguntas.all())

    def form(self, data=None):
        return AtendimentoForm(data, empresa=self.e, roteiro=self.r)

    def test_gera_um_campo_por_pergunta_com_rotulo_numerado(self):
        f = self.form()
        self.assertEqual(f.fields[f"p_{self.p1.pk}"].label, "1. Decide a compra?")
        self.assertEqual(f.fields[f"p_{self.p3.pk}"].label, "3. Detalhes")
        self.assertEqual(f.perguntas, [self.p1, self.p2, self.p3])

    def test_ordem_decisor_perguntas_observacoes_proximo(self):
        nomes = list(self.form().fields)
        self.assertEqual(nomes[0], "decisor")
        self.assertEqual(nomes[-2:], ["observacoes", "proximo_contato"])

    def test_sim_nao_tem_somente_duas_escolhas(self):
        f = self.form().fields[f"p_{self.p1.pk}"]
        self.assertEqual([c[0] for c in f.choices], ["Sim", "Não"])

    def test_opcoes_vem_da_pergunta_com_item_vazio(self):
        f = self.form().fields[f"p_{self.p2.pk}"]
        self.assertEqual([c[0] for c in f.choices], ["", "Imediato", "Sem previsão"])

    def test_obrigatoriedade_respeita_a_pergunta(self):
        f = self.form()
        self.assertTrue(f.fields[f"p_{self.p1.pk}"].required)
        self.assertFalse(f.fields[f"p_{self.p2.pk}"].required)

    def test_decisor_limitado_a_empresa(self):
        self.assertEqual(list(self.form().fields["decisor"].queryset), [self.d])

    def test_valido_somente_com_obrigatorias(self):
        self.assertTrue(self.form({f"p_{self.p1.pk}": "Sim"}).is_valid())

    def test_obrigatoria_ausente_invalida(self):
        f = self.form({f"p_{self.p2.pk}": "Imediato"})
        self.assertFalse(f.is_valid())
        self.assertIn(f"p_{self.p1.pk}", f.errors)

    def test_opcao_fora_da_lista_invalida(self):
        f = self.form({f"p_{self.p1.pk}": "Talvez"})
        self.assertIn(f"p_{self.p1.pk}", f.errors)
        f = self.form({f"p_{self.p1.pk}": "Sim", f"p_{self.p2.pk}": "Outra coisa"})
        self.assertIn(f"p_{self.p2.pk}", f.errors)

    def test_roteiro_sem_perguntas(self):
        r = criar_roteiro(ciclo=9, nome="Vazio")
        self.assertTrue(AtendimentoForm({}, empresa=self.e, roteiro=r).is_valid())
