# CRM Veículos (Django)

    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python manage.py makemigrations crm
    python manage.py migrate
    python manage.py createsuperuser      # usuário "staff" pode definir a métrica diária
    python manage.py runserver

Acesse http://127.0.0.1:8000 (login em /contas/login/). Dados também em /admin/.
IA (opcional): `export ANTHROPIC_API_KEY=...` — sem chave, usa sugestões por regras.
Colunas do estoque aceitas: código, placa, marca, modelo*, ano, cor, km, valor*, desconto técnico.
python manage.py seed_roteiros   # cria roteiros padrão; edite em /admin > Roteiros

## Testes

    python manage.py test                       # roda toda a suíte (crm/tests/)
    python manage.py test crm.tests.test_views  # um módulo
    pip install -r requirements-dev.txt
    coverage run manage.py test && coverage report -m

### Testes de navegador (opcional)

    pip install -r requirements-dev.txt          # inclui selenium (Chrome ou Firefox instalado)
    python manage.py test --tag e2e              # só os de navegador
    python manage.py test --exclude-tag e2e      # só os unitários
    E2E_BROWSER=firefox python manage.py test --tag e2e
Sem Selenium ou navegador, os testes de navegador são pulados automaticamente.

## Atualização v0.6 — veículos e métricas
O modelo de veículos e de métricas mudou. Se você já gerou migrações/banco com a versão anterior
(sem dados importantes), recomeçar é o caminho mais simples:

    rm -f db.sqlite3 crm/migrations/0*.py
    python manage.py makemigrations crm && python manage.py migrate
    python manage.py seed_roteiros && python manage.py createsuperuser

Colunas aceitas na importação: Empresa, Placa*, Categoria, Marca, Modelo*, Cor, KM, TP (tempo de pátio),
Loja, Código FIPE, Valor FIPE, Valor Chamada*, Desconto Técnico. (* obrigatórias)

## Atualização v0.7 — avaliação técnica, mídia, nota, negociação e propostas
- Estoque: cada veículo tem avaliação técnica por item (aspecto Bom/Regular/Ruim, gasto previsto e observações), fotos e vídeos, e observações gerais. A nota de 0 a 10 é calculada por regras ou pela IA.
- Negociação: o vendedor reduz o desconto de cada veículo, de 0% até o limite da métrica para o modelo. Cada ajuste fica registrado.
- Propostas: ficam salvas com os veículos, o preço final, o desconto aplicado, a métrica da ocasião, a nota técnica e o histórico de negociação.

Migrações: depois de atualizar o código, rode `python manage.py makemigrations crm` e `python manage.py migrate`.
