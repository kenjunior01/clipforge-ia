# 🚀 ClipForge IA — Backend SaaS + Web App

Backend completo em **FastAPI** para a plataforma ClipForge IA, com autenticação JWT, banco de dados, créditos, pagamentos via **Paysuite (M-Pesa / eMola)**, fila de tarefas e API REST — e a **aplicação web** (servida pelo próprio FastAPI em `/`) para registar, criar vídeos, comprar planos/créditos e acompanhar pagamentos.

---

## 🖥️ Aplicação web (`/`)

Abra `http://localhost:8000/` (ou o domínio do deploy) para usar a interface completa:

- **Estúdio** — criar tarefas de vídeo (9:16, 16:9, 1:1), aplicar modelos de roteiro, importar lotes CSV e acompanhar a fila de renderização
- **Planos** — assinaturas de 30 dias com pagamento M-Pesa ou e-Mola (checkout Paysuite + acompanhamento automático)
- **Créditos** — saldo, pacotes avulsos e histórico de movimentos
- **Pagamentos** — histórico de checkouts e sincronização manual com a Paysuite
- **Conta** — dados pessoais e utilização

A interface é HTML/CSS/JS sem build (módulos `frontend.py`, `frontend_css.py`, `frontend_js.py`) e fala com a mesma API documentada em `/docs`.

> As tarefas criadas ficam com estado **Na fila** até um worker de renderização as consumir e reportar o progresso via `POST /internal/tasks/{task_id}/status`. Se uma tarefa falhar, os créditos e a cota mensal são devolvidos automaticamente (uma única vez).

---

## 📁 Estrutura

```
backend/
├── main.py              # Aplicação FastAPI com todas as rotas (inclui a app em /)
├── frontend.py          # Página HTML da aplicação web
├── frontend_css.py      # Estilos da aplicação web
├── frontend_js.py       # Lógica da aplicação web (sem dependências)
├── config.py            # Configurações via variáveis de ambiente
├── database.py          # Conexão SQLAlchemy + sessão
├── models.py            # Modelos: User, Subscription, VideoTask, Payment
├── credits_model.py     # Modelos de créditos (UserCredit, CreditTransaction)
├── credits_schema.py    # Schemas e catálogo de pacotes de créditos
├── credits_service.py   # Lógica de saldo, consumo e histórico de créditos
├── catalog.py           # Catálogo único de preços/planos no servidor
├── schemas.py           # Schemas Pydantic (validação de entrada/saída)
├── auth.py              # Autenticação JWT + hash de senha (bcrypt)
├── payments.py          # Cliente da API Paysuite (checkout e links)
├── payments_service.py  # Checkout, webhook HMAC, sincronização e entrega idempotente
├── tasks.py             # Tarefas de vídeo, limites por plano e estorno em falha
├── batch.py             # Importação de lotes CSV
├── script_templates.py  # Modelos de roteiro
├── docs_page.py         # Documentação HTML da API (/docs)
├── tests/               # Testes automatizados (pytest + TestClient)
├── requirements.txt     # Dependências Python
├── .env.example         # Exemplo de variáveis de ambiente
└── README.md            # Este arquivo
```

---

## 🛠️ Instalação

### 1. Clone e entre na pasta
```powershell
cd MoneyPrinterTurbo/backend
```

### 2. Crie o ambiente virtual e instale dependências
```powershell
uv sync
# ou
pip install -r requirements.txt
```

### 3. Configure as variáveis de ambiente
```powershell
copy .env.example .env
```
Edite o `.env` com seus valores reais, especialmente:
- `SECRET_KEY` — chave secreta para JWT
- `PAYSUITE_API_KEY` / `PAYSUITE_API_SECRET` — credenciais do Paysuite
- `DATABASE_URL` — banco de dados (SQLite por padrão, PostgreSQL para produção)

### 4. Execute o servidor
```powershell
uv run uvicorn main:app --reload --host 0.0.0.0 --port 8000
# ou
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

A aplicação e a API estarão disponíveis em:
- **Aplicação web:** http://localhost:8000/
- **API:** http://localhost:8000 (documentação em http://localhost:8000/docs)
- **OpenAPI JSON:** http://localhost:8000/openapi.json
- **Estado do serviço:** http://localhost:8000/health

### Testes

```bash
cd backend
.venv/bin/python -m pytest -q
```

Os testes usam SQLite temporário e um cliente Paysuite falso — não fazem chamadas reais.

---

## 🔐 Autenticação

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `/auth/register` | POST | Cadastro de usuário |
| `/auth/token` | POST | Login (retorna JWT access token) |
| `/auth/me` | GET | Dados do usuário autenticado |

### Exemplo de login
```bash
curl -X POST http://localhost:8000/auth/token \
  -d "email=usuario@email.com&password=senha123"
```

Use o token retornado no header `Authorization: Bearer <token>` para acessar rotas protegidas.

---

## 📋 Planos de assinatura

| Plano | Preço (MZN) | Vídeos/mês | Duração máx. |
|-------|-------------|------------|--------------|
| Grátis | 0 | 5 | 60s |
| Starter | 150 | 30 | 120s |
| Pro | 350 | 100 | 300s |
| Business | 750 | Ilimitado | 600s |

Endpoint: `GET /plans`

### Assinar um plano
```bash
curl -X POST http://localhost:8000/users/me/subscribe \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"plan": "starter"}'
```

---

## 🎬 Vídeos

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `/videos` | POST | Criar nova tarefa de geração de vídeo |
| `/videos/{task_id}` | GET | Consultar status de um vídeo |
| `/videos/{task_id}` | DELETE | Excluir um vídeo |
| `/users/me/videos` | GET | Listar vídeos do usuário |
| `/users/me/stats` | GET | Estatísticas do usuário |

### Criar vídeo
```bash
curl -X POST http://localhost:8000/videos \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "video_subject": "Como economizar energia em casa",
    "video_script": "Roteiro customizado opcional...",
    "aspect_ratio": "9:16",
    "video_count": 1
  }'
```

---

## 💳 Pagamentos

O valor de cada checkout é sempre calculado no servidor a partir de `catalog.py`; o plano ou os créditos só são entregues depois de o pagamento ser confirmado (uma única vez).

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `/payments/options` | GET | Planos, pacotes, métodos disponíveis e links de pagamento |
| `/payments/checkout` | POST | Checkout para plano ou créditos (`method`: `mpesa`, `emola`, `paypal` ou `link`) |
| `/payments/me` | GET | Histórico de pagamentos do utilizador |
| `/payments/{id}` | GET | Consultar pagamento (sincroniza com o provider se estiver pendente) |
| `/payments/{id}/sync` | POST | Forçar sincronização/captura no provider |
| `/payments/links` | POST | Criar um link Paysuite pela API (requer `PAYSUITE_API_TOKEN`) |
| `/webhook/paysuite` | POST | Webhook Paysuite (`X-Signature` = HMAC-SHA256 do corpo) |
| `/webhook/paypal` | POST | Webhook PayPal (assinatura verificada na API oficial) |
| `/internal/payments/{id}/confirm` | POST | Confirmar manualmente um pagamento pendente (`X-Internal-API-Key`) |

### Métodos suportados

- **M-Pesa / e-Mola (Paysuite)** — checkout dinâmico pela API Paysuite (`PAYSUITE_API_TOKEN`) e confirmação automática por webhook ou sincronização.
- **Link Paysuite (`link`)** — usa um link de pagamento alojado criado no painel da Paysuite, indexado pelo id do plano/pacote em `PAYSUITE_PAYMENT_LINKS` (por omissão a assinatura **Pro** usa `https://paysuite.tech/l/k0h9kj54dfx4`). Sem token da API, os botões M-Pesa/e-Mola usam automaticamente este link quando existe um para o item. Como o link alojado não tem confirmação automática, o pagamento é confirmado pela equipa com:

```bash
curl -X POST https://SEU-BACKEND/internal/payments/1/confirm \
  -H "X-Internal-API-Key: $INTERNAL_API_KEY"
```

- **PayPal (`paypal`)** — pedidos Orders v2 em USD (`price_usd`), aprovação no PayPal e captura automática na sincronização (`GET /payments/{id}`, `POST /payments/{id}/sync` ou ao voltar para `/pagamento/sucesso?token=<order_id>`). A confirmação por webhook `PAYMENT.CAPTURE.COMPLETED` é recomendada. Requer `PAYPAL_CLIENT_ID`, `PAYPAL_CLIENT_SECRET` e `PAYPAL_MODE` (`sandbox`/`live`); `PAYPAL_WEBHOOK_ID` é necessário para o webhook.

### Checkout
```bash
curl -X POST http://localhost:8000/payments/checkout \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"purpose": "subscription", "plan": "pro", "method": "link"}'
```

### Webhooks
Configure na dashboard da Paysuite e do PayPal:
```
https://seu-dominio.com/webhook/paysuite
https://seu-dominio.com/webhook/paypal
```

---

## 🤖 Geração de roteiro com IA (Vercel AI Gateway)

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `/ai/status` | GET | Indica se a geração com IA está configurada e qual o modelo |
| `/ai/script` | POST | Gera título, gancho, cenas, roteiro e hashtags a partir do tema |

A autenticação no Gateway é feita com o token OIDC da Vercel (`VERCEL_OIDC_TOKEN`, automático no preview e em deploys) ou `AI_GATEWAY_API_KEY` fora da Vercel. O modelo predefinido é `openai/gpt-4o-mini` (`AI_GATEWAY_MODEL`). No estúdio da aplicação o botão **Gerar roteiro com IA** preenche o roteiro do formulário.

```bash
curl -X POST http://localhost:8000/ai/script \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{"subject": "Como poupar energia em casa", "aspect_ratio": "9:16"}'
```

---

## 🗄️ Base de dados (Neon Postgres)

Em produção/preview a integração **Neon** injeta `DATABASE_URL`/`POSTGRES_URL` e o backend usa esse Postgres automaticamente (o schema é criado no arranque). Em desenvolvimento local sem essas variáveis é usado SQLite (`DATABASE_URL=sqlite:///./clipforge_local.db`). O `config.py` lê `backend/.env` e, como fallback, `../.env.development.local`.

---

## 🔗 WebUI Streamlit (legado)

A aplicação web SaaS é servida pelo próprio backend em `/`. A WebUI Streamlit em `webui/Main.py` continua a existir como ferramenta local de geração de vídeo no desktop e **não** está ligada a esta API (login, créditos e pagamentos).

Se precisar de a consumir, adicione o endereço dela em `CORS_ORIGINS` no `.env` e use os endpoints documentados em `/docs`.

---

## 🐳 Docker (opcional)

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY . .
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

---

## 📊 Limites por plano (aplicados automaticamente)

O backend verifica os limites do plano antes de permitir a criação de cada vídeo:
- Contador mensal é resetado automaticamente a cada mês
- Usuários no plano Grátis têm limite de 5 vídeos/mês
- Usuários pagos têm limites conforme o plano contratado

---

## ⚠️ Notas importantes

1. **Banco de dados:** SQLite é usado por padrão para desenvolvimento. Para produção, configure `DATABASE_URL` para PostgreSQL.
2. **Paysuite:** As chaves da API são necessárias para pagamentos reais. Em desenvolvimento, os endpoints de pagamento ainda funcionam mas retornarão erro se as chaves não estiverem configuradas.
3. **Webhook:** Configure o webhook no Paysuite para confirmação automática de pagamentos.
4. **Senhas:** São armazenadas com hash bcrypt — nunca em texto puro.

---

## 🆘 Suporte

Para dúvidas sobre integração com a WebUI Streamlit ou expansão do backend, consulte a documentação da ClipForge IA ou abra um issue no repositório.
