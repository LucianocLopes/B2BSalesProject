# Como contribuir (TDD + git)

## Fluxo para cada mudança
1. Crie uma branch: `git switch -c feature/<assunto>` (ou `fix/<assunto>`).
2. **Vermelho:** escreva primeiro o teste que descreve o comportamento. Rode e confirme que ele **falha** pelo motivo esperado:
   `python manage.py test crm.tests.<modulo>.<Classe>.<teste>`
3. **Verde:** escreva o menor código que faz o teste passar.
4. **Refatore:** melhore o código mantendo a suíte verde.
5. Rode a suíte completa antes de commitar:
   `python manage.py test --exclude-tag e2e` (e `--tag e2e` quando mexer em telas).
6. Commit pequeno, com mensagem no formato `tipo: descrição` (feat, fix, refactor, test, docs, chore).
7. Atualize `README.md` e a documentação quando a regra de negócio mudar.

## Regras
- Nenhum commit com a suíte vermelha.
- Mudança de regra de negócio (preço, margem, desconto, cadência) começa por um teste da regra.
- Migrações são commitadas junto com a mudança de modelo (`makemigrations crm`).
- Não commitar `db.sqlite3`, `media/` nem `.env` (já estão no `.gitignore`).
