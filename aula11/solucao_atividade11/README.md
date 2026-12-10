# AgroFeira — Atividade 11: API do catálogo

Projeto Django da API REST da AgroFeira Paragominas.

## Recursos publicados

- `GET /api/produtos/` e `GET /api/produtos/<slug>/`: catálogo com busca, ordenação, categoria e mês.
- `POST /api/pedidos/` e `GET /api/pedidos/<codigo>/`: criação e consulta de pedido por código.
- `GET /api/produtores/` e `GET /api/produtores/<slug>/`: lista e detalhe de produtores, com produtos aninhados.
- `GET /api/pontos-retirada/` e `GET /api/pontos-retirada/<id>/`: pontos, produtores associados e filtro `?produtor=<slug>`.
- `GET /api/schema/`: schema OpenAPI.
- `GET /api/docs/`: documentação Swagger.

As rotas de produtos, produtores e pontos são somente leitura. A rota de pedidos aceita criação e consulta individual, sem endpoint de listagem.

## Instalação e verificação local

Na pasta `aula11/solucao_atividade11`:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py spectacular --validate --file /tmp/schema.yml
python manage.py makemigrations --check --dry-run
python manage.py test
```

O banco de testes é criado e descartado pelo Django. Não é necessário carregar dados reais para executar a suíte.

## Dados de demonstração

Há fixtures em `catalogo/fixtures/catalogo.json` e `pedidos/fixtures/pedidos.json`. Para povoar uma instalação de demonstração, carregue primeiro o catálogo e depois os pontos de retirada:

```bash
python manage.py loaddata catalogo
python manage.py loaddata pedidos --exclude pedidos.pedido --exclude pedidos.itempedido
```

A segunda operação exclui pedidos e itens de pedido da fixture. Não use a fixture completa de pedidos em uma instalação pública sem revisar seu conteúdo.

## Publicação

O domínio de demonstração utilizado na atividade é:

https://joaodocexx.pythonanywhere.com

Documentação pública:

https://joaodocexx.pythonanywhere.com/api/docs/

Configure `SECRET_KEY`, `ALLOWED_HOSTS` e `CSRF_TRUSTED_ORIGINS` por variáveis de ambiente no servidor. Não versione o arquivo `.env`.

## Integração contínua

O workflow `.github/workflows/testes-django.yml` executa `check`, valida o schema OpenAPI, verifica migrações e roda a suíte completa em pushes e pull requests para `main`.
