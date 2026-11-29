# SYSTEM HUB

Plataforma de gerenciamento de sistemas e projetos.

## Estado desta versão

**Milestone 0.1 — fundação técnica.** Esta etapa entrega uma API FastAPI, dashboard responsivo, endpoints de saúde e imagem Docker. Ela ainda não implementa autenticação, banco de dados, gestão de arquivos/projetos, execução isolada de código, backups ou painel administrativo completo.

## Executar localmente

Requer Python 3.12 ou superior.

```bash
python -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Abra `http://localhost:8080`. A documentação OpenAPI fica em `/docs`.

## Configuração

- `PORT`: porta HTTP fornecida pela plataforma (padrão 8080).
- `SYSTEM_HUB_DATA_DIR`: diretório de dados persistentes (padrão `/data`).

## Railway

1. Crie um projeto Railway dedicado ao SYSTEM HUB.
2. Conecte este repositório e selecione a branch de desenvolvimento após revisão.
3. Adicione um volume persistente montado em `/data`.
4. Configure `SYSTEM_HUB_DATA_DIR=/data`.
5. Configure o healthcheck para `/health/ready`.
6. Antes de uso real multiusuário, adicionar PostgreSQL, autenticação, autorização e armazenamento de objetos.

## Segurança e próximos marcos

A execução de projetos deve ocorrer em workers isolados, nunca como comandos arbitrários dentro do processo da API. Implementar limites de CPU, memória, tempo, rede e tamanho de saída, além de autenticação, autorização por projeto, auditoria e backups testados.
