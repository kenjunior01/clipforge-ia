# 🚀 ClipForge IA — Backend SaaS

Backend completo em **FastAPI** para a plataforma ClipForge IA, com autenticação JWT, banco de dados, pagamentos via **Paysuite (M-Pesa / eMola)**, fila de tarefas e API REST.

---

## 📁 Estrutura

```
backend/
├── main.py              # Aplicação FastAPI com todas as rotas
├── config.py            # Configurações via variáveis de ambiente
├── database.py          # Conexão SQLAlchemy + sessão
├── models.py            # Modelos: User, Subscription, VideoTask, Payment
├── schemas.py           # Schemas Pydantic (validação de entrada/saída)
├── auth.py              # Autenticação JWT + hash de senha (bcrypt)
├── payments.py          # Integração Paysuite (M-Pesa / eMola)
├── tasks.py             # Gerenciamento de tarefas de vídeo + limites por plano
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

A API estará disponível em:
- **API:** http://localhost:8000
- **Documentação interativa (Swagger):** http://localhost:8000/docs
- **ReDoc:** http://localhost:8000/redoc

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

## 💳 Pagamentos (Paysuite — M-Pesa / eMola)

| Endpoint | Método | Descrição |
|----------|--------|-----------|
| `/payments/create` | POST | Criar solicitação de pagamento móvel |
| `/payments/{id}` | GET | Consultar pagamento |
| `/webhook/paysuite` | POST | Webhook do Paysuite (confirmação automática) |

### Criar pagamento
```bash
curl -X POST http://localhost:8000/payments/create \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" \
  -d '{
    "amount_mzn": 150,
    "operator": "m-pesa",
    "phone": "+258821234567",
    "description": "Plano Starter ClipForge IA"
  }'
```

### Configurar webhook no Paysuite
Na dashboard do Paysuite, aponte o webhook para:
```
https://seu-dominio.com/webhook/paysuite
```

---

## 🔗 Conectando com a WebUI (Streamlit)

A WebUI existente em `webui/Main.py` pode consumir esta API via HTTP. Você precisará:

1. Rodar o backend na porta 8000
2. Configurar `CORS_ORIGINS` no `.env` para incluir o endereço da WebUI
3. Adicionar chamadas à API no frontend Streamlit (login, cadastro, criação de vídeo, consulta de status)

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