# Enviando o projeto ao GitHub (passo a passo)

Estado atual do repositório local: branch `main`, commits existentes, **sem remote** (ainda não foi ao GitHub).

## 0. Uma vez só: configurar o Git

```bash
git config --global user.name  "Seu Nome"
git config --global user.email "seu-email@exemplo.com"   # o mesmo e-mail da conta GitHub
```

## 1. Aplicar os arquivos novos e conferir segredos

```bash
# remover o placeholder antigo (agora existe a pasta core/tests/)
git rm core/tests.py

# acrescentar ao .gitignore (se ainda não houver)
printf '\n# Docker / Django\nstaticfiles/\nmedia/\n' >> .gitignore

# conferir: .env e .venv DEVEM aparecer como ignorados
git check-ignore -v .env .venv

# conferir: este comando NÃO pode listar nada
git ls-files | grep -E '(^|/)\.env$'
```

> ⚠️ `env.example` vai para o GitHub (sem valores secretos). `.env` **nunca**.

## 2. Revisar e commitar (em partes lógicas)

```bash
git status
```

```bash
# a) correções de configuração
git add B2BSales/settings.py
git commit -m "FIX - settings: BASE_DIR, ALLOWED_HOSTS, templates absolutos, DATABASE_URL, static"

# b) testes + configuração do VS Code
git add core/tests B2BSales/tests .vscode .coveragerc pytest.ini requirements-dev.txt
git commit -m "TEST - testes unitarios (core e projeto) e configuracao do VS Code"

# c) docker
git add Dockerfile docker docker-compose.yml docker-compose.override.yml .dockerignore \
        .gitattributes requirements-docker.txt env.example .gitignore
git commit -m "FEAT - docker: Dockerfile, compose (web + postgres) e entrypoint"

# d) CI + documentação
git add .github docs README.md
git commit -m "DOCS - README, guias de Docker e GitHub, CI com GitHub Actions"
```

Se aparecer algo inesperado no `git status` (por exemplo `db.sqlite3` ou `staticfiles/`), **não adicione**:
inclua no `.gitignore`.

## 3. Criar o repositório no GitHub

1. Acesse https://github.com/new
2. **Repository name:** `B2B_Project`
3. Visibilidade: **Private** (recomendado enquanto o projeto não for público)
4. **Não marque** *Add a README*, *.gitignore* nem *license* (você já tem esses arquivos localmente; marcar cria conflito no primeiro push)
5. Clique em **Create repository**

## 4. Autenticação (escolha uma)

**Opção A – GitHub CLI (mais simples)**
```bash
gh auth login        # siga o assistente (GitHub.com → HTTPS → login pelo navegador)
```

**Opção B – HTTPS com token**
O GitHub **não aceita a senha da conta**. Crie um *Personal Access Token*: Settings → Developer settings →
Personal access tokens → *Fine-grained* → acesso ao repositório com permissão **Contents: Read and write**.
Use o token no lugar da senha quando o `git push` pedir.

**Opção C – SSH**
```bash
ssh-keygen -t ed25519 -C "seu-email@exemplo.com"
cat ~/.ssh/id_ed25519.pub     # copie e cole em GitHub → Settings → SSH and GPG keys
ssh -T git@github.com         # testar
```

## 5. Conectar e enviar

```bash
git remote add origin https://github.com/SEU_USUARIO/B2B_Project.git
# (SSH: git@github.com:SEU_USUARIO/B2B_Project.git)

git branch -M main
git push -u origin main
```

Conferir: `git remote -v` e `git log --oneline`.

## 6. Verificar no GitHub

- O arquivo **`.env` não aparece** na lista de arquivos.
- Aba **Actions**: o workflow *CI* deve rodar sozinho (testes + build do Docker). Esperado: ✅ verde.
- O `README.md` aparece na página inicial do repositório.

## 7. Fluxo de trabalho diário

```bash
git switch main && git pull                  # atualizar
git switch -c feat/cadastro-de-clientes      # uma branch por tarefa

# ... programar e testar ...
python manage.py test                        # ou docker compose run --rm web python manage.py test

git add .
git commit -m "FEAT - cadastro de clientes"
git push -u origin feat/cadastro-de-clientes
```

Depois, no GitHub: **Compare & pull request** → aguarde o CI ficar verde → **Merge**. Então:

```bash
git switch main && git pull
git branch -d feat/cadastro-de-clientes
```

## 8. Proteger a branch `main` (recomendado)

GitHub → *Settings* → *Branches* → *Add branch ruleset* para `main`:
- Require a pull request before merging
- Require status checks to pass → selecione **Testes (Django)**

## 9. Segredos

- Chaves de API/senhas ficam no `.env` local ou em **Settings → Secrets and variables → Actions** (para o CI/deploy).
- **Se um segredo já foi commitado:** apagar o arquivo depois **não** remove do histórico. Troque (revogue) a chave
  imediatamente. Depois, se necessário, limpe o histórico com `git filter-repo`.

## 10. Erros comuns

| Mensagem | Solução |
|---|---|
| `remote origin already exists` | `git remote set-url origin <URL>` |
| `Authentication failed` | HTTPS exige token (não a senha); ou use `gh auth login` / SSH |
| `rejected ... fetch first` / histórico não relacionado | Você criou o repositório com README. Resolva com `git pull origin main --allow-unrelated-histories` e depois `git push` |
| `src refspec main does not match any` | Ainda não há commit: faça o passo 2 |
