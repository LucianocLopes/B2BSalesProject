import base64
import shutil
import tempfile
from datetime import timedelta
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from crm.models import (AnaliseIA, Atendimento, Decisor, Empresa, FotoVisita, Interacao, Metrica, Resposta, Veiculo,
                        Visita)
from .factories import (criar_empresa, criar_interacao, criar_metrica, criar_roteiro, criar_usuario, criar_veiculo,
                        dados_metrica)

PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
CAB = "Placa;Modelo;Marca;TP;Valor Chamada;Desconto Técnico\n"
CSV3 = CAB + "AAA1A11;Uno;Fiat;10;30000;1000\nBBB2B22;Gol;VW;45;40000;0\nCCC3C33;Palio;Fiat;60;50000;2000\n"


class LogadoTestCase(TestCase):
    def setUp(self):
        self.user = criar_usuario()
        self.client.force_login(self.user)
        self.empresa = criar_empresa()


class AcessoTests(TestCase):
    def test_anonimo_e_redirecionado_ao_login(self):
        e = criar_empresa()
        alvos = [("dashboard", []), ("empresa_lista", []), ("empresa_nova", []), ("empresa_detalhe", [e.pk]),
                 ("empresa_editar", [e.pk]), ("decisor_novo", [e.pk]), ("interacao_nova", [e.pk]),
                 ("visita_nova", [e.pk]), ("atendimento_novo", [e.pk]), ("estoque", []),
                 ("estoque_importar", []), ("metrica", []), ("lote", [])]
        for nome, args in alvos:
            r = self.client.get(reverse(nome, args=args))
            self.assertEqual(r.status_code, 302, nome)
            self.assertTrue(r.url.startswith(reverse("login")), nome)

    def test_acoes_post_exigem_login(self):
        e = criar_empresa()
        r = self.client.post(reverse("empresa_analisar", args=[e.pk]))
        self.assertTrue(r.url.startswith(reverse("login")))
        self.assertEqual(AnaliseIA.objects.count(), 0)

    def test_pagina_de_login(self):
        r = self.client.get(reverse("login"))
        self.assertEqual(r.status_code, 200)
        self.assertTemplateUsed(r, "registration/login.html")

    def test_login_e_logout(self):
        criar_usuario("ana")
        r = self.client.post(reverse("login"), {"username": "ana", "password": "senha-teste"})
        self.assertRedirects(r, reverse("dashboard"))
        self.client.post(reverse("logout"))
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)


class DashboardTests(LogadoTestCase):
    def test_lista_pendentes_ordenados_por_dias(self):
        a = criar_empresa(razao_social="A", nome_fantasia="A")
        b = criar_empresa(razao_social="B", nome_fantasia="B")
        c = criar_empresa(razao_social="C", nome_fantasia="C")
        d = criar_empresa(razao_social="D", nome_fantasia="D", ativo=False)
        criar_interacao(a, dias=31)
        criar_interacao(b, dias=26)
        criar_interacao(c, dias=5)
        criar_interacao(d, dias=40)
        r = self.client.get(reverse("dashboard"))
        self.assertEqual([e.pk for e in r.context["fila"]], [a.pk, b.pk])
        self.assertEqual(r.context["total"], 4)  # self.empresa + a + b + c (inativa fora)

    def test_sem_pendencias(self):
        self.assertContains(self.client.get(reverse("dashboard")), "Nenhum cliente pendente")

    def test_exibe_aviso_sem_metrica(self):
        self.assertContains(self.client.get(reverse("dashboard")), "sem métrica definida")
        m = criar_metrica()
        r = self.client.get(reverse("dashboard"))
        self.assertContains(r, "métrica vigente")
        self.assertEqual(r.context["metrica"], m)


class EmpresaViewsTests(LogadoTestCase):
    def test_lista_e_busca(self):
        criar_empresa(razao_social="Alfa Transportes", nome_fantasia="Alfa", cnpj="11.111.111/0001-11", cidade="Santos")
        criar_empresa(razao_social="Beta Pecas", nome_fantasia="Beta", cnpj="22.222.222/0001-22", cidade="Campinas")
        nomes = lambda q: [str(e) for e in self.client.get(reverse("empresa_lista"), {"q": q}).context["empresas"]]
        self.assertEqual(len(nomes("")), 3)
        self.assertEqual(nomes("santos"), ["Alfa"])
        self.assertEqual(nomes("22.222"), ["Beta"])
        self.assertEqual(nomes("beta"), ["Beta"])
        self.assertEqual(nomes("inexistente"), [])

    def test_criar_empresa(self):
        r = self.client.post(reverse("empresa_nova"), {"razao_social": "Nova Ltda", "nome_fantasia": "Nova",
                                                       "tipo_negocio": "locadora", "ativo": "on"})
        e = Empresa.objects.get(razao_social="Nova Ltda")
        self.assertRedirects(r, reverse("empresa_detalhe", args=[e.pk]))
        self.assertEqual(e.tipo_negocio, "locadora")

    def test_criar_empresa_invalida(self):
        r = self.client.post(reverse("empresa_nova"), {"razao_social": ""})
        self.assertEqual(r.status_code, 200)
        self.assertIn("razao_social", r.context["form"].errors)
        self.assertEqual(Empresa.objects.count(), 1)

    def test_editar_empresa(self):
        url = reverse("empresa_editar", args=[self.empresa.pk])
        self.assertEqual(self.client.get(url).status_code, 200)
        self.client.post(url, {"razao_social": "Empresa Teste Ltda", "nome_fantasia": "Renomeada", "ativo": "on"})
        self.empresa.refresh_from_db()
        self.assertEqual(self.empresa.nome_fantasia, "Renomeada")

    def test_detalhe_exibe_dados_e_proximos_roteiros(self):
        Decisor.objects.create(empresa=self.empresa, nome="Marcos Lima", cargo="Sócio")
        lig = criar_roteiro(ciclo=1, canal="ligacao")
        vis = criar_roteiro(ciclo=2, canal="visita")
        AnaliseIA.objects.create(empresa=self.empresa, texto="Sugestão de teste")
        r = self.client.get(reverse("empresa_detalhe", args=[self.empresa.pk]))
        self.assertContains(r, "Marcos Lima")
        self.assertContains(r, "Sugestão de teste")
        self.assertEqual((r.context["prox_lig"], r.context["prox_vis"]), (lig, vis))

    def test_detalhe_exibe_roteiros_respondidos(self):
        rot = criar_roteiro(perguntas=[("sim_nao", "Pergunta visível?")])
        a = Atendimento.objects.create(empresa=self.empresa, roteiro=rot, observacoes="Obs do atendimento")
        Resposta.objects.create(atendimento=a, pergunta_texto="Pergunta visível?", valor="Sim")
        r = self.client.get(reverse("empresa_detalhe", args=[self.empresa.pk]))
        self.assertContains(r, "Pergunta visível?")
        self.assertContains(r, "Obs do atendimento")

    def test_detalhe_inexistente_da_404(self):
        self.assertEqual(self.client.get(reverse("empresa_detalhe", args=[9999])).status_code, 404)


class DecisorViewsTests(LogadoTestCase):
    def test_criar_decisor_vinculado_a_empresa(self):
        r = self.client.post(reverse("decisor_novo", args=[self.empresa.pk]), {"nome": "Ana", "cargo": "Compradora"})
        self.assertRedirects(r, reverse("empresa_detalhe", args=[self.empresa.pk]))
        self.assertEqual(Decisor.objects.get(nome="Ana").empresa, self.empresa)

    def test_editar_decisor(self):
        d = Decisor.objects.create(empresa=self.empresa, nome="Ana")
        self.client.post(reverse("decisor_editar", args=[self.empresa.pk, d.pk]), {"nome": "Ana Maria", "cargo": "Diretora"})
        d.refresh_from_db()
        self.assertEqual((d.nome, d.cargo), ("Ana Maria", "Diretora"))

    def test_nao_edita_decisor_de_outra_empresa(self):
        outra = criar_empresa(razao_social="Outra")
        d = Decisor.objects.create(empresa=outra, nome="Alheio")
        r = self.client.get(reverse("decisor_editar", args=[self.empresa.pk, d.pk]))
        self.assertEqual(r.status_code, 404)

    def test_nome_obrigatorio(self):
        r = self.client.post(reverse("decisor_novo", args=[self.empresa.pk]), {"nome": ""})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Decisor.objects.count(), 0)


class InteracaoViewTests(LogadoTestCase):
    def test_registra_contato_e_reinicia_contagem(self):
        criar_interacao(self.empresa, dias=29)
        url = reverse("interacao_nova", args=[self.empresa.pk])
        r = self.client.post(url, {"tipo": "ligacao", "resumo": "Falei com o cliente", "resposta_cliente": "Quer ampliar",
                                   "proximo_contato": "2026-12-15"})
        self.assertRedirects(r, reverse("empresa_detalhe", args=[self.empresa.pk]))
        i = self.empresa.interacoes.first()
        self.assertEqual((i.resumo, i.usuario, i.empresa), ("Falei com o cliente", self.user, self.empresa))
        self.assertEqual(Empresa.objects.get(pk=self.empresa.pk).dias_sem_contato, 0)

    def test_decisor_de_outra_empresa_e_rejeitado(self):
        alheio = Decisor.objects.create(empresa=criar_empresa(razao_social="Outra"), nome="Alheio")
        r = self.client.post(reverse("interacao_nova", args=[self.empresa.pk]),
                             {"tipo": "ligacao", "resumo": "x", "decisor": alheio.pk})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Interacao.objects.count(), 0)


@override_settings(MEDIA_ROOT=tempfile.mkdtemp())
class VisitaViewTests(LogadoTestCase):
    @classmethod
    def tearDownClass(cls):
        from django.conf import settings
        shutil.rmtree(settings.MEDIA_ROOT, ignore_errors=True)
        super().tearDownClass()

    def dados(self, **extra):
        d = {"data": "2026-11-20", "espaco_fisico": "Pátio coberto", "veiculos_observados": "3 vans",
             "necessidades": "Renovar vans", "resumo": "Boa visita", "proximo_contato": "2026-12-10"}
        d.update(extra)
        return d

    def test_registra_visita_com_fotos_e_interacao(self):
        fotos = [SimpleUploadedFile("a.png", PNG, "image/png"), SimpleUploadedFile("b.png", PNG, "image/png"),
                 SimpleUploadedFile("nota.txt", b"texto", "text/plain")]
        r = self.client.post(reverse("visita_nova", args=[self.empresa.pk]), self.dados(fotos=fotos))
        self.assertRedirects(r, reverse("empresa_detalhe", args=[self.empresa.pk]))
        v = Visita.objects.get()
        self.assertEqual((v.empresa, v.usuario, v.espaco_fisico), (self.empresa, self.user, "Pátio coberto"))
        self.assertEqual(FotoVisita.objects.filter(visita=v).count(), 2)  # .txt ignorado
        i = v.interacao
        self.assertEqual((i.tipo, i.resumo, i.resposta_cliente), ("visita", "Boa visita", "Renovar vans"))
        self.assertEqual(i.empresa, self.empresa)

    def test_resumo_padrao_quando_vazio(self):
        self.client.post(reverse("visita_nova", args=[self.empresa.pk]), self.dados(resumo=""))
        self.assertEqual(Visita.objects.get().interacao.resumo, "Visita presencial")

    def test_visita_sem_fotos_e_valida(self):
        self.client.post(reverse("visita_nova", args=[self.empresa.pk]), self.dados())
        self.assertEqual(FotoVisita.objects.count(), 0)
        self.assertEqual(Visita.objects.count(), 1)

    def test_data_obrigatoria(self):
        r = self.client.post(reverse("visita_nova", args=[self.empresa.pk]), self.dados(data=""))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((Visita.objects.count(), Interacao.objects.count()), (0, 0))

    def test_visita_aparece_no_historico_com_foto(self):
        foto = SimpleUploadedFile("a.png", PNG, "image/png")
        self.client.post(reverse("visita_nova", args=[self.empresa.pk]), self.dados(fotos=[foto]))
        r = self.client.get(reverse("empresa_detalhe", args=[self.empresa.pk]))
        self.assertContains(r, "Pátio coberto")
        self.assertContains(r, "/media/visitas/")


class AnaliseViewTests(LogadoTestCase):
    @override_settings(ANTHROPIC_API_KEY="")
    def test_post_gera_analise(self):
        r = self.client.post(reverse("empresa_analisar", args=[self.empresa.pk]))
        self.assertRedirects(r, reverse("empresa_detalhe", args=[self.empresa.pk]))
        a = AnaliseIA.objects.get()
        self.assertEqual((a.empresa, a.fonte), (self.empresa, "regras"))

    def test_get_nao_gera_analise(self):
        r = self.client.get(reverse("empresa_analisar", args=[self.empresa.pk]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(AnaliseIA.objects.count(), 0)

    def test_empresa_inexistente(self):
        self.assertEqual(self.client.post(reverse("empresa_analisar", args=[9999])).status_code, 404)


class AtendimentoViewTests(LogadoTestCase):
    def setUp(self):
        super().setUp()
        self.rot = criar_roteiro(ciclo=1, perguntas=[("sim_nao", "Decide a compra?", "", True),
                                                     ("opcoes", "Prazo", "Imediato\nSem previsão"),
                                                     ("texto", "Detalhes")])
        self.p1, self.p2, self.p3 = list(self.rot.perguntas.all())
        self.url = reverse("atendimento_novo", args=[self.empresa.pk])

    def dados(self, **extra):
        d = {f"p_{self.p1.pk}": "Sim", f"p_{self.p2.pk}": "Imediato", f"p_{self.p3.pk}": "",
             "observacoes": "Boa conversa", "proximo_contato": ""}
        d.update(extra)
        return d

    def test_exibe_roteiro_do_ciclo(self):
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["roteiro"], self.rot)
        self.assertContains(r, "Decide a compra?")
        self.assertContains(r, "Abertura")

    def test_sem_roteiro_redireciona_com_erro(self):
        r = self.client.get(self.url, {"canal": "visita"}, follow=True)
        self.assertRedirects(r, reverse("empresa_detalhe", args=[self.empresa.pk]))
        self.assertTrue(any("seed_roteiros" in str(m) for m in r.context["messages"]))

    def test_registra_atendimento_respostas_e_interacao(self):
        r = self.client.post(self.url, self.dados())
        self.assertRedirects(r, reverse("empresa_detalhe", args=[self.empresa.pk]))
        a = Atendimento.objects.get()
        self.assertEqual((a.empresa, a.roteiro, a.canal, a.usuario, a.observacoes),
                         (self.empresa, self.rot, "ligacao", self.user, "Boa conversa"))
        respostas = {x.pergunta_texto: x.valor for x in a.respostas.all()}
        self.assertEqual(respostas, {"Decide a compra?": "Sim", "Prazo": "Imediato", "Detalhes": ""})
        i = a.interacao
        self.assertEqual((i.tipo, i.resumo, i.empresa), ("ligacao", "Boa conversa", self.empresa))
        self.assertEqual(i.resposta_cliente, "Decide a compra?: Sim; Prazo: Imediato")  # vazias omitidas

    def test_resumo_padrao_sem_observacoes(self):
        self.client.post(self.url, self.dados(observacoes=""))
        self.assertEqual(Atendimento.objects.get().interacao.resumo, f"Roteiro: {self.rot}")

    def test_registra_proximo_contato_na_interacao(self):
        self.client.post(self.url, self.dados(proximo_contato="2026-12-20"))
        self.assertEqual(str(Atendimento.objects.get().interacao.proximo_contato), "2026-12-20")

    def test_avanca_para_o_proximo_ciclo(self):
        r2 = criar_roteiro(ciclo=2)
        self.client.post(self.url, self.dados())
        self.assertEqual(self.client.get(self.url).context["roteiro"], r2)

    def test_pergunta_obrigatoria_ausente_nao_grava(self):
        r = self.client.post(self.url, self.dados(**{f"p_{self.p1.pk}": ""}))
        self.assertEqual(r.status_code, 200)
        self.assertEqual((Atendimento.objects.count(), Interacao.objects.count(), Resposta.objects.count()), (0, 0, 0))

    def test_canal_visita_grava_interacao_de_visita(self):
        vis = criar_roteiro(ciclo=3, canal="visita", perguntas=[("texto", "Estrutura")])
        p = vis.perguntas.first()
        self.client.post(self.url + "?canal=visita", {f"p_{p.pk}": "Boa", "observacoes": "", "proximo_contato": ""})
        a = Atendimento.objects.get()
        self.assertEqual((a.roteiro, a.canal, a.interacao.tipo), (vis, "visita", "visita"))

    def test_canal_invalido_usa_ligacao(self):
        self.assertEqual(self.client.get(self.url, {"canal": "pombo"}).context["canal"], "ligacao")

    def test_roteiro_escolhido_manualmente(self):
        r2 = criar_roteiro(ciclo=2)
        self.assertEqual(self.client.get(self.url, {"roteiro": r2.pk}).context["roteiro"], r2)

    def test_roteiro_inativo_ou_inexistente_da_404(self):
        inativo = criar_roteiro(ciclo=5, ativo=False)
        self.assertEqual(self.client.get(self.url, {"roteiro": inativo.pk}).status_code, 404)
        self.assertEqual(self.client.get(self.url, {"roteiro": 9999}).status_code, 404)

    def test_exibe_roteiro_do_tipo_da_empresa(self):
        espec = criar_roteiro(ciclo=1, tipo="oficina", nome="Oficina — Descoberta")
        self.empresa.tipo_negocio = "oficina"
        self.empresa.save()
        self.assertEqual(self.client.get(self.url).context["roteiro"], espec)


class EstoqueViewsTests(LogadoTestCase):
    def test_lista_somente_ativos_com_preco_minimo_sem_metrica(self):
        criar_metrica()
        criar_veiculo(modelo="Strada", tempo_patio=45, valor_chamada=Decimal("52000"), desconto_tecnico=Decimal("2000"))
        criar_veiculo(modelo="Inativo", ativo=False)
        r = self.client.get(reverse("estoque"))
        itens = list(r.context["page"])
        self.assertEqual([v.modelo for v in itens], ["Strada"])
        self.assertEqual(itens[0].valor_chamada_com_desconto, Decimal("50000.00"))  # preço mínimo: sem métrica
        self.assertEqual(itens[0].limite_unit, Decimal("3"))  # máximo para 1 unidade (TP acima do limite, sem lote)

    def test_limite_unitario_usa_regra_de_tp(self):
        criar_metrica(curto="1", longo="4")
        criar_veiculo(modelo="Novo", tempo_patio=10)
        criar_veiculo(modelo="Antigo", tempo_patio=90)
        limites = {v.modelo: v.limite_unit for v in self.client.get(reverse("estoque")).context["page"]}
        self.assertEqual(limites, {"Novo": Decimal("1"), "Antigo": Decimal("4")})

    def test_sem_metrica_nao_ha_desconto_permitido(self):
        criar_veiculo(valor_chamada=Decimal("50000"))
        r = self.client.get(reverse("estoque"))
        v = list(r.context["page"])[0]
        self.assertEqual(v.limite_unit, Decimal("0"))
        self.assertContains(r, "Defina a métrica do dia")

    def test_lista_mostra_campos_e_checkbox_de_lote(self):
        v = criar_veiculo(placa="ABC1D23", codigo_fipe="005678-9", loja="Loja Norte", categoria="SUV")
        r = self.client.get(reverse("estoque"))
        for trecho in ("ABC1D23", "005678-9", "Loja Norte", "SUV", f'value="{v.pk}"', 'name="ids"', "Simular lote", "Atualizar cálculo", "Desconto (%)"):
            self.assertContains(r, trecho)

    def test_busca(self):
        criar_veiculo(marca="Fiat", modelo="Strada", placa="AAA1A11")
        criar_veiculo(marca="VW", modelo="Gol", placa="BBB2B22")
        busca = lambda q: [v.modelo for v in self.client.get(reverse("estoque"), {"q": q}).context["page"]]
        self.assertEqual(busca("fiat"), ["Strada"])
        self.assertEqual(busca("bbb2"), ["Gol"])
        self.assertEqual(busca("gol"), ["Gol"])

    def test_filtros_por_cadastros(self):
        a = criar_veiculo(marca="Fiat", loja="L1", categoria="SUV", empresa="E1", modelo="A")
        b = criar_veiculo(marca="VW", loja="L2", categoria="Sedã", empresa="E2", modelo="B")
        filtrar = lambda **kw: [v.modelo for v in self.client.get(reverse("estoque"), kw).context["page"]]
        self.assertEqual(filtrar(marca=a.marca.pk), ["A"])
        self.assertEqual(filtrar(loja=b.loja.pk), ["B"])
        self.assertEqual(filtrar(categoria=a.categoria.pk), ["A"])
        self.assertEqual(filtrar(empresa=b.empresa.pk), ["B"])
        self.assertEqual(filtrar(marca=a.marca.pk, loja=b.loja.pk), [])
        self.assertEqual(sorted(filtrar(marca="abc")), ["A", "B"])  # valor inválido é ignorado

    def test_paginacao_padrao_de_20_mantem_filtros(self):
        for i in range(55):
            criar_veiculo(modelo=f"M{i:02d}")
        r = self.client.get(reverse("estoque"), {"q": "M"})
        self.assertEqual(len(r.context["page"]), 20)
        self.assertContains(r, "page=2")
        self.assertContains(r, "q=M")
        self.assertEqual(len(self.client.get(reverse("estoque"), {"q": "M", "page": 3}).context["page"]), 15)

    def test_estoque_vazio(self):
        self.assertContains(self.client.get(reverse("estoque")), "Estoque vazio")

    def test_importar_csv(self):
        arq = SimpleUploadedFile("e.csv", CSV3.encode())
        r = self.client.post(reverse("estoque_importar"), {"arquivo": arq}, follow=True)
        self.assertRedirects(r, reverse("estoque"))
        self.assertEqual(Veiculo.objects.count(), 3)
        self.assertTrue(any("3 novos" in str(m) for m in r.context["messages"]))

    def test_importar_com_substituir(self):
        criar_veiculo(modelo="Antigo", placa="ZZZ9Z99")
        self.client.post(reverse("estoque_importar"), {"arquivo": SimpleUploadedFile("e.csv", CSV3.encode()), "substituir": "on"})
        self.assertFalse(Veiculo.objects.get(placa="ZZZ9Z99").ativo)

    def test_importar_arquivo_invalido_mostra_erro(self):
        r = self.client.post(reverse("estoque_importar"), {"arquivo": SimpleUploadedFile("e.csv", b"Marca;Cor\nFiat;Branco\n")})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(any("Erro na importação" in str(m) for m in r.context["messages"]))
        self.assertEqual(Veiculo.objects.count(), 0)

    def test_importar_sem_arquivo(self):
        r = self.client.post(reverse("estoque_importar"), {})
        self.assertEqual(r.status_code, 200)
        self.assertIn("arquivo", r.context["form"].errors)


class LoteViewTests(LogadoTestCase):
    def simular(self, *veiculos, **extra):
        return self.client.get(reverse("lote"), {"ids": [v.pk for v in veiculos], **extra})

    def test_lote_de_tres_veiculos_com_tp_acima_do_limite(self):
        criar_metrica()
        vs = [criar_veiculo(tempo_patio=45, valor_chamada=Decimal("50000")) for _ in range(3)]
        r = self.simular(*vs)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["qtd"], 3)
        self.assertEqual([i.desconto.total for i in r.context["itens"]], [Decimal("5")] * 3)  # 3% + 2% escalonado
        self.assertEqual([i.preco_final for i in r.context["itens"]], [Decimal("47500.00")] * 3)
        self.assertEqual(r.context["totais"]["total_final"], Decimal("142500.00"))
        self.assertEqual(r.context["totais"]["economia"], Decimal("7500.00"))

    def test_lote_misturando_tp_curto_e_longo(self):
        criar_metrica()
        curto, longo = criar_veiculo(tempo_patio=10), criar_veiculo(tempo_patio=40)
        itens = {i.veiculo.pk: i for i in self.simular(curto, longo).context["itens"]}
        self.assertEqual((itens[curto.pk].desconto.total, itens[curto.pk].desconto.escalonavel), (Decimal("3"), False))
        self.assertEqual((itens[longo.pk].desconto.total, itens[longo.pk].desconto.escalonavel), (Decimal("4"), True))

    def test_dia_com_escalonamento_para_todos(self):
        criar_metrica(todos=True)
        vs = [criar_veiculo(tempo_patio=5) for _ in range(2)]
        self.assertEqual([i.desconto.total for i in self.simular(*vs).context["itens"]], [Decimal("4")] * 2)

    def test_faixa_de_tp_fora_do_escalonamento(self):
        criar_metrica(faixas=((45, 60, 1, False),))
        vs = [criar_veiculo(tempo_patio=50) for _ in range(3)]
        self.assertEqual([i.desconto.total for i in self.simular(*vs).context["itens"]], [Decimal("4")] * 3)

    def test_um_veiculo_nao_escalona(self):
        criar_metrica()
        r = self.simular(criar_veiculo(tempo_patio=45))
        self.assertEqual(r.context["itens"][0].desconto.total, Decimal("3"))
        self.assertContains(r, "Simulação de lote — 1 veículo")

    def test_sem_metrica_sem_desconto(self):
        r = self.simular(criar_veiculo(valor_chamada=Decimal("1000")), criar_veiculo(valor_chamada=Decimal("1000")))
        self.assertEqual([i.preco_final for i in r.context["itens"]], [Decimal("1000.00")] * 2)
        self.assertContains(r, "Sem métrica definida")

    def test_sem_selecao_volta_ao_estoque_com_aviso(self):
        r = self.client.get(reverse("lote"), follow=True)
        self.assertRedirects(r, reverse("estoque"))
        self.assertTrue(any("Selecione" in str(m) for m in r.context["messages"]))

    def test_ids_invalidos_e_inativos_sao_ignorados(self):
        ativo, inativo = criar_veiculo(), criar_veiculo(ativo=False)
        r = self.client.get(reverse("lote"), {"ids": [ativo.pk, inativo.pk, "abc", 99999]})
        self.assertEqual(r.context["qtd"], 1)

    def test_somente_inativos_volta_ao_estoque(self):
        r = self.simular(criar_veiculo(ativo=False))
        self.assertEqual(r.status_code, 302)


class MetricaViewTests(TestCase):
    def setUp(self):
        self.staff = criar_usuario("coord", staff=True)
        self.url = reverse("metrica")
        self.hoje = timezone.localdate()

    def test_usuario_comum_nao_acessa(self):
        self.client.force_login(criar_usuario("vend"))
        self.assertEqual(self.client.get(self.url).status_code, 302)
        self.assertEqual(self.client.post(self.url, {"limite_tp": 30}).status_code, 302)
        self.assertEqual(Metrica.objects.count(), 0)

    def test_primeira_abertura_cria_a_metrica_do_dia_com_o_padrao(self):
        self.client.force_login(self.staff)
        r = self.client.get(self.url)
        self.assertEqual(r.status_code, 200)
        m = Metrica.objects.get()
        self.assertEqual((m.data, m.limite_tp, m.desconto_tp_curto, m.desconto_tp_longo), (self.hoje, 30, Decimal("3"), Decimal("3")))
        self.assertEqual([(e.qtd_minima, e.acrescimo) for e in m.escalas.all()],
                         [(1, Decimal("0")), (2, Decimal("1")), (3, Decimal("2"))])
        self.assertContains(r, "Escalonamento por quantidade")

    def test_copia_as_regras_da_metrica_anterior(self):
        criar_metrica(data=self.hoje - timedelta(days=3), limite_tp=45, curto="2", longo="4", escalas=((2, "1.5"),))
        self.client.force_login(self.staff)
        self.client.get(self.url)
        m = Metrica.objects.get(data=self.hoje)
        self.assertEqual((m.limite_tp, m.desconto_tp_curto, m.desconto_tp_longo), (45, Decimal("2"), Decimal("4")))
        self.assertEqual([(e.qtd_minima, e.acrescimo) for e in m.escalas.all()], [(2, Decimal("1.50"))])
        self.assertEqual(Metrica.objects.count(), 2)

    def test_abrir_de_novo_nao_duplica(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        self.client.get(self.url)
        self.assertEqual(Metrica.objects.count(), 1)

    def test_salvar_regras_basicas(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        m = Metrica.objects.get()
        d = dados_metrica(m, limite_tp=45, desconto_tp_curto="2.5", desconto_tp_longo="4", escalonado_para_todos="on",
                          observacao="Dia de feirão")
        r = self.client.post(self.url, d)
        self.assertRedirects(r, reverse("estoque"))
        m.refresh_from_db()
        self.assertEqual((m.limite_tp, m.desconto_tp_curto, m.desconto_tp_longo, m.escalonado_para_todos, m.observacao, m.definido_por),
                         (45, Decimal("2.50"), Decimal("4.00"), True, "Dia de feirão", self.staff))
        self.assertEqual(Metrica.objects.count(), 1)

    def test_altera_acrescimo_de_uma_escala_existente(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        m = Metrica.objects.get()
        d = dados_metrica(m)
        d["esc-1-acrescimo"] = "1.5"  # 2 carros
        self.client.post(self.url, d)
        self.assertEqual(m.escalas.get(qtd_minima=2).acrescimo, Decimal("1.50"))

    def test_adiciona_escala_e_faixa(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        m = Metrica.objects.get()
        d = dados_metrica(m)
        d.update({"esc-TOTAL_FORMS": 4, "esc-3-qtd_minima": 5, "esc-3-acrescimo": "3",
                  "fx-TOTAL_FORMS": 1, "fx-0-descricao": "TP alto", "fx-0-tp_min": 90, "fx-0-tp_max": "",
                  "fx-0-acrescimo": "1", "fx-0-entra_no_escalonamento": "on"})
        r = self.client.post(self.url, d)
        self.assertRedirects(r, reverse("estoque"))
        self.assertEqual(m.escalas.get(qtd_minima=5).acrescimo, Decimal("3.00"))
        f = m.faixas.get()
        self.assertEqual((f.descricao, f.tp_min, f.tp_max, f.acrescimo, f.entra_no_escalonamento), ("TP alto", 90, None, Decimal("1.00"), True))

    def test_faixa_fora_do_escalonamento(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        d = dados_metrica(Metrica.objects.get())
        d.update({"fx-TOTAL_FORMS": 1, "fx-0-tp_min": 45, "fx-0-tp_max": 60, "fx-0-acrescimo": "1"})  # sem a marcação
        self.client.post(self.url, d)
        self.assertFalse(Metrica.objects.get().faixas.get().entra_no_escalonamento)

    def test_remove_escala(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        m = Metrica.objects.get()
        d = dados_metrica(m)
        d["esc-2-DELETE"] = "on"  # 3 carros
        self.client.post(self.url, d)
        self.assertEqual([e.qtd_minima for e in m.escalas.all()], [1, 2])

    def test_faixa_invalida_nao_grava(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        m = Metrica.objects.get()
        d = dados_metrica(m, desconto_tp_curto="9")
        d.update({"fx-TOTAL_FORMS": 1, "fx-0-tp_min": 60, "fx-0-tp_max": 40, "fx-0-acrescimo": "1"})
        r = self.client.post(self.url, d)
        self.assertEqual(r.status_code, 200)
        m.refresh_from_db()
        self.assertEqual((m.desconto_tp_curto, m.faixas.count()), (Decimal("3.00"), 0))

    def test_escala_repetida_nao_grava(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        d = dados_metrica(Metrica.objects.get())
        d.update({"esc-TOTAL_FORMS": 4, "esc-3-qtd_minima": 2, "esc-3-acrescimo": "9"})
        self.assertEqual(self.client.post(self.url, d).status_code, 200)
        self.assertEqual(Metrica.objects.get().escalas.count(), 3)

    def test_percentual_invalido_nao_grava(self):
        self.client.force_login(self.staff)
        self.client.get(self.url)
        d = dados_metrica(Metrica.objects.get(), desconto_tp_longo="150")
        self.assertEqual(self.client.post(self.url, d).status_code, 200)
        self.assertEqual(Metrica.objects.get().desconto_tp_longo, Decimal("3.00"))

    def test_nao_altera_metricas_de_dias_anteriores(self):
        ontem = criar_metrica(data=self.hoje - timedelta(days=1), curto="1", longo="1")
        self.client.force_login(self.staff)
        self.client.get(self.url)
        hoje = Metrica.objects.get(data=self.hoje)
        self.client.post(self.url, dados_metrica(hoje, desconto_tp_curto="8"))
        ontem.refresh_from_db()
        self.assertEqual(ontem.desconto_tp_curto, Decimal("1.00"))
        self.assertEqual(Metrica.objects.get(data=self.hoje).desconto_tp_curto, Decimal("8.00"))
