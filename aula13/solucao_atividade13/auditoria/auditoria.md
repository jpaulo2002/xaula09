# Auditoria de implantação — AgroFeira de <seu nome>

Endereço público: https://<seu-usuário>.pythonanywhere.com
Repositório: <endereço>   ·   Commit auditado (7 caracteres): <código>

Cada verificação tem cinco itens: o que verifiquei, como verifiquei, a evidência, o resultado
e a documentação que sustenta. Falhar é um bom resultado, se for verdadeiro.

## Verificação 1 — Os e-mails do servidor não estão no repositório

- **O que verifiquei:** se a pasta `emails_enviados/`, que pode conter dados pessoais de compradores, foi versionada.
- **Como verifiquei:** executei `git ls-files | grep emails_enviados`, `git log --all --oneline -- aula13/solucao_atividade13/emails_enviados`, `grep -n emails_enviados aula13/solucao_atividade13/.gitignore` e `git check-ignore -v`.
- **Evidência:** nenhum arquivo rastreado; nenhum registro no histórico; regra encontrada na linha 23 do `.gitignore`; `git check-ignore` confirmou que a pasta é ignorada.
- **Resultado:** passou — sem a regra do `.gitignore`, um `git add .` poderia incluir os arquivos de e-mail no próximo commit.
- **Documentação que sustenta:** Git — *gitignore* (https://git-scm.com/docs/gitignore): documenta como padrões no arquivo `.gitignore` excluem arquivos não rastreados da seleção do Git.

## Verificação 2 — O cache reduz consultas ao banco na lista pública de produtos

- **O que verifiquei:** se a segunda requisição à lista pública de produtos reutiliza a resposta armazenada em cache.
- **Como verifiquei:** limpei o cache e fiz duas requisições consecutivas a `/produtos/`, usando `CaptureQueriesContext` para contar as consultas SQL.
- **Evidência:** primeira requisição: HTTP 200, 4 consultas SQL e 7.054 bytes; segunda requisição: HTTP 200, 0 consultas SQL e 7.054 bytes. O conteúdo foi idêntico e o Debug Toolbar não foi ativado.
- **Resultado:** passou — a segunda requisição reutilizou a resposta armazenada, sem executar consultas SQL adicionais.
- **Documentação que sustenta:** Django — *The cache framework* (https://docs.djangoproject.com/en/6.1/topics/cache/): documenta o armazenamento e a reutilização de dados em cache para reduzir operações repetidas.

## Verificação 3 — Cabeçalhos de segurança e validação do domínio

- **O que verifiquei:** se a aplicação envia cabeçalhos básicos de proteção e rejeita requisições com domínio não autorizado.
- **Como verifiquei:** usei o Django `Client` para acessar `/produtos/` com `localhost` e, em seguida, com `dominio-invalido.example`.
- **Evidência:** página pública respondeu HTTP 200 com `Content-Security-Policy: default-src 'self'`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY` e `Referrer-Policy: same-origin`. O domínio não autorizado recebeu HTTP 400 (`DisallowedHost`).
- **Resultado:** passou — os cabeçalhos foram enviados e o host inválido foi rejeitado.
- **Documentação que sustenta:** Django — *Security in Django* (https://docs.djangoproject.com/en/6.1/topics/security/): descreve as proteções de segurança disponíveis no framework, incluindo cabeçalhos e validação de `ALLOWED_HOSTS`.

## Verificação 4 — O painel de pedidos respeita as permissões do produtor

- **O que verifiquei:** se somente produtores autenticados podem consultar os pedidos que contêm seus próprios produtos e se o painel é somente leitura.
- **Como verifiquei:** executei `python manage.py test api.tests.PainelPedidosProdutorTests -v 2`.
- **Evidência:** seis testes aprovados: painel somente leitura; produtor lista seus pedidos; produtor consulta detalhe próprio; pedido de outro produtor retorna 404; anônimo recebe 401; usuário comum recebe 403. Operações POST e PATCH retornaram 405.
- **Resultado:** passou — autenticação, autorização e isolamento dos pedidos foram confirmados pelos testes.
- **Documentação que sustenta:** Django REST Framework — *Permissions* (https://www.django-rest-framework.org/api-guide/permissions/): explica como permissões restringem o acesso aos recursos da API.

## Demonstração de sabotagem controlada

- **Regra alterada temporariamente:** removi `EhProdutor` da lista de permissões de `PainelPedidoViewSet`, mantendo apenas `IsAuthenticated`.
- **Teste executado:** `python manage.py test api.tests.PainelPedidosProdutorTests.test_usuario_comum_recebe_403 -v 2`.
- **Evidência da falha:** o teste falhou como esperado: HTTP 200 recebido, quando o comportamento correto era HTTP 403.
- **Conclusão:** a ausência da permissão específica permitiu que um usuário comum acessasse o painel.
- **Restauração:** a permissão ` [IsAuthenticated, EhProdutor]` foi restaurada imediatamente; `py_compile` confirmou a sintaxe válida.

## O aplicativo de celular do produtor

- O aplicativo será desenvolvido para Android e iOS, consumindo a API REST da AgroFeira por HTTPS.
- `POST /api/token/` autentica o produtor com usuário e senha e retorna o token de acesso.
- O aplicativo enviará o token nas requisições protegidas pelo cabeçalho `Authorization: Token <token>`.
- O token ficará armazenado com segurança no Android Keystore ou no iOS Keychain, nunca em texto simples ou nos registros do aplicativo.
- `GET /api/produtos/` permitirá consultar os produtos disponíveis na feira.
- `GET /api/painel/pedidos/` retornará os pedidos que contêm produtos do produtor autenticado.
- `GET /api/painel/pedidos/{codigo}/` permitirá consultar os detalhes de um pedido específico do produtor.
- Para mostrar os pedidos da semana, o aplicativo consultará o painel, percorrerá as páginas retornadas pela API e filtrará os registros pelo campo `criado_em`.
- Com HTTP 200, os dados serão interpretados e exibidos; a lista mostrará comprador, ponto de retirada, itens, quantidades e total.
- Com HTTP 401, o aplicativo invalidará o token local e solicitará novo acesso ao produtor.
- Com HTTP 429, respeitará o cabeçalho `Retry-After`, quando fornecido, e aguardará antes de tentar novamente.
- Sem conexão, exibirá a última consulta salva localmente, identificando-a como desatualizada, e atualizará os dados quando a conexão voltar.
- A API ainda não oferece filtro de período no servidor, alteração de status dos pedidos pelo produtor nem notificações push de novos pedidos.

