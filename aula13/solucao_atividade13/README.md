# AgroFeira — Atividade 12

Projeto da AgroFeira com API REST e portal web para compradores.

## Recursos

- API Django REST.
- Autenticação por token.
- Controle de permissões e limitação de requisições.
- Registro de requisições e tempo de resposta.
- Portal independente para compradores.
- Integração do portal com a API.
- Validação e confirmação de pedidos.

## Instalação

```bash
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py check
python manage.py test
```

## Execução

API (porta 8000):

```bash
python manage.py runserver 0.0.0.0:8000
```

Portal (porta 8001, em outro terminal):

```bash
cd cliente
python manage.py runserver 0.0.0.0:8001
```

## Segurança

Não versione arquivos .env, tokens, chaves secretas ou bancos locais.
