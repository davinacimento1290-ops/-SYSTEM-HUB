# SYSTEM HUB

Plataforma web para gerenciar contas, projetos, arquivos, versões e backups.

## Implementado nesta branch

- Cadastro, login com JWT, consulta da conta atual e papéis de usuário.
- A primeira conta cadastrada recebe o papel de administrador inicial; as seguintes recebem papel de usuário.
- Projetos: criar, listar, editar e excluir com isolamento por proprietário.
- Arquivos: upload, download, substituição versionada e consulta do histórico.\n- Cota de armazenamento de 2 GiB por conta, somando arquivos, todas as versões e cópias de backups; uploads e restaurações são recusados antes de ultrapassar a cota.\n- Endpoint autenticado `GET /api/v1/account/storage` informa uso, espaço disponível e detalhamento.
- Backups: snapshots de arquivos e versões no armazenamento de objetos, listagem, restauração sem sobrescrever os arquivos existentes e exclusão.
- Armazenamento local para desenvolvimento e S3 compatível para produção.
- Migrações Alembic e imagem Docker executada como usuário não-root.
- Executor em modo deny-by-default: não executa comandos no processo da API. A integração com sandbox externo permanece bloqueada até um provedor isolado ser configurado e validado.

## Desenvolvimento local

Requer Python 3.12+.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8080
```

Abra `http://localhost:8080`; documentação OpenAPI: `/docs`.

## Variáveis

| Variável | Uso |
|---|---|
| `DATABASE_URL` | PostgreSQL em produção; SQLite apenas para desenvolvimento |
| `JWT_SECRET` | Segredo aleatório forte, com pelo menos 32 caracteres |
| `ENVIRONMENT` | Use `production` na implantação |
| `STORAGE_BACKEND` | `s3` em produção; `local` apenas em desenvolvimento |
| `S3_ENDPOINT_URL` | Endpoint do bucket S3 compatível |
| `S3_BUCKET` | Nome do bucket privado |
| `S3_ACCESS_KEY_ID` | Chave do bucket |
| `S3_SECRET_ACCESS_KEY` | Segredo do bucket |
| `SYSTEM_HUB_DATA_DIR` | Reservado para dados locais persistentes; arquivos de produção usam S3 |
| `MAX_UPLOAD_BYTES` | Limite por envio individual (padrão 25 MiB) |\n| `ACCOUNT_STORAGE_QUOTA_BYTES` | Cota total por conta em bytes (padrão 2 GiB) |

Os nomes das variáveis S3 correspondem às configurações internas `S3_*`; não coloque credenciais no GitHub.

## Railway — implantação

1. Crie um projeto Railway dedicado ao SYSTEM HUB.
2. Adicione PostgreSQL e um serviço conectado à branch de produção revisada.
3. Adicione um bucket S3 compatível e configure endpoint, bucket e credenciais como variáveis secretas.
4. Configure `DATABASE_URL` usando a referência do serviço PostgreSQL.
5. Configure `JWT_SECRET` com um segredo aleatório forte e `ENVIRONMENT=production`.
6. Configure `STORAGE_BACKEND=s3` e as variáveis S3.
7. Healthcheck: `/health/ready`. O container aplica `alembic upgrade head` antes de iniciar a API.
8. Confirme deploy, migrações, login, upload, restauração e persistência antes de liberar o domínio.

## Segurança e limitações conhecidas

- Tokens de acesso expiram; a interface guarda o token apenas na sessão do navegador.
- Arquivos são armazenados com chaves geradas pelo servidor e limite por envio. A cota total de 2 GiB por conta soma todas as versões e os snapshots de backup; o padrão por envio continua em 25 MiB para limitar consumo de memória.
- A primeira conta é administradora; controle o primeiro cadastro durante a inicialização.
- Não existe recuperação de senha por e-mail nesta etapa; ainda requer integração SMTP e fluxo de token de uso único.
- O executor não está ativo. Railway web containers não são tratados como fronteira de segurança para executar código arbitrário. É obrigatório integrar um provedor de sandbox com isolamento real, limites de CPU/memória/tempo, política de rede e auditoria antes de habilitar execuções.
- Backups são snapshots no bucket configurado; retenção externa, cópia fora da conta e testes automáticos de restauração ainda precisam ser configurados.

## Estado

Esta branch contém a implementação de aplicação. Ainda não há implantação Railway confirmada. Nenhum segredo ou recurso de nuvem foi criado por este commit.
