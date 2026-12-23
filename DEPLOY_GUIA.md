# 🚀 ClipForge IA — Guia Completo de Deploy e Lançamento

Este documento ensina, passo a passo, como colocar a ClipForge IA no ar, do frontend ao backend SaaS com pagamentos (M-Pesa / eMola via Paysuite), incluindo as opções de hospedagem mais acessíveis e um roadmap de funcionalidades para tornar o produto "super completo".

---

## 1. Arquitetura Final

```
┌─────────────────┐      HTTP/REST       ┌──────────────────┐
│  WebUI (Streamlit│ ───────────────────►│  Backend FastAPI │
│  porta 8080     │                      │  porta 8000      │
└─────────────────┘                      └────────┬─────────┘
                                                 │
                                  ┌──────────────▼──────────────┐
                                  │  Banco de dados (SQLite/PG) │
                                  │  Redis (fila de tarefas)    │
                                  └──────────────┬──────────────┘
                                                 │
                                  ┌──────────────▼──────────────┐
                                  │  Paysuite API (M-Pesa/eMola)│
                                  └─────────────────────────────┘
```

---

## 2. Opções de Hospedagem (mais acessíveis)

### A. Backend (FastAPI)

| Provedor | Plano gratuito/básico | Custo médio | Nota |
|----------|----------------------|-------------|------|
| **Render** | 512 MB RAM, spindown após inatividade | Grátis / $7/mês | Fácil deploy via Git |
| **Railway** | $5 de crédito inicial | ~$5/mês | Muito fácil, suporta Docker |
| **Fly.io** | Pequenas instâncias grátis | ~$2-5/mês | Bom para apps containers |
| **PythonAnywhere** | 1 web app grátis | ~$5/mês | Simples, bom para iniciantes |
| **VPS (Hetzner/DigitalOcean)** | Desde $4/mês | $4-10/mês | Controle total, exige mais config |

### B. Frontend (Streamlit)

O Streamlit roda localmente. Para hospedar:
- **Streamlit Community Cloud** (grátis, repositório público no GitHub)
- **VPS próprio** (mesmo servidor do backend)
- **Render/Railway** (assim como o backend)

### C. Banco de dados

- **SQLite** (arquivo local) — grátis, bom para começar
- **Supabase** (PostgreSQL grátis até 500 MB) — recomendado
- **Neon** (PostgreSQL serverless grátis) — recomendado
- **Render PostgreSQL** — grátis até certo limite

### D. Redis (fila de tarefas)

- **Redis Cloud** (grátis até 30 MB)
- **Upstash Redis** (serverless, grátis inicial)
- **VPS próprio** (instalar Redis)

### E. Armazenamento de vídeos

Os vídeos gerados ficam no diretório `storage/tasks/`. Para produção:
- **AWS S3** (pago por uso, barato)
- **Cloudflare R2** (sem taxa de egresso, recomendado)
- **Google Cloud Storage**
- **Disco local do VPS** (mais simples, mas não escala)

---

## 3. Passo a Passo do Deploy

### Passo 1: Preparar o repositório

Certifique-se de que todos os arquivos estão no Git:

```powershell
cd MoneyPrinterTurbo
git init
git add .
git commit -m "ClipForge IA — versão inicial com backend SaaS"
git branch -M main
```

Crie um repositório no GitHub e envie:

```powershell
git remote add origin https://github.com/SEU_USUARIO/clipforge-ia.git
git push -u origin main
```

### Passo 2: Variáveis de ambiente (.env)

Crie o arquivo `.env` na pasta `backend/`:

```env
APP_NAME=ClipForge IA
APP_VERSION=1.0.0
DEBUG=false
SECRET_KEY=gere-uma-chave-secreta-muito-longa-aqui
DATABASE_URL=sqlite:///./clipforge.db
# ou para Produção:
# DATABASE_URL=postgresql+psycopg2://usuario:senha@host:5432/clipforge

REDIS_URL=redis://localhost:6379

PAYSUITE_API_KEY=sua_chave_paysuite
PAYSUITE_API_SECRET=seu_segredo_paysuite
PAYSUITE_BASE_URL=https://api.paysuite.co
PAYSUITE_WEBHOOK_SECRET=seu_segredo_webhook

CORS_ORIGINS=https://seu-frontend.com,http://localhost:8080
```

**⚠️ Nunca commite o `.env` no Git.** Adicione ao `.gitignore`.

### Passo 3: Deploy do Backend (exemplo com Render)

1. Acesse https://render.com e conecte seu GitHub
2. Crie um "Web Service" apontando para o repositório `clipforge-ia`
3. Escolha a pasta `backend/` como root
4. Build command: `pip install -r requirements.txt`
5. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
6. Adicione as variáveis de ambiente no painel do Render
7. Deploy

### Passo 4: Deploy do Frontend (Streamlit)

**Opção A: Streamlit Community Cloud (grátis)**
1. Acesse https://streamlit.io/cloud
2. Conecte o GitHub
3. Selecione o arquivo `webui/Main.py`
4. Deploy

**Opção B: Mesmo VPS do backend**
Rodar ambos na mesma máquina, backend na porta 8000, frontend na 8080.

### Passo 5: Banco de dados (Produção)

Recomendo **Supabase** (https://supabase.com):
1. Crie um projeto gratuito
2. Pegue a URL de conexão PostgreSQL
3. Coloque no `DATABASE_URL` do `.env`
4. O FastAPI cria as tabelas automaticamente via `Base.metadata.create_all`

### Passo 6: Pagamentos (Paysuite)

1. Cadastre-se no https://paysuite.co
2. Obtenha API Key e Secret
3. Configure o webhook para: `https://seu-dominio.com/webhook/paysuite`
4. Teste com modo sandbox primeiro
5. Ative pagamentos reais (M-Pesa / eMola)

---

## 4. Funcionalidades Extras Sugeridas (para "Super Completo")

Abaixo estão funcionalidades que você pode adicionar para diferenciar a ClipForge IA:

### 🔥 Prioridade Alta (fáceis de implementar)

| Funcionalidade | Descrição | Complexidade |
|---------------|-----------|--------------|
| **Sistema de créditos** | Cada vídeo consome créditos; usuário compra pacotes | Média |
| **Marca d'água personalizada** | Usuário envia seu logo; aparece no vídeo | Baixa |
| **Agendamento de postagem** | Agendar vídeo para TikTok/IG/YT em data futura | Média |
| **Templates de roteiro** | Roteiros prontos por nicho (vendas, educação, entretenimento) | Baixa |
| **Histórico detalhado** | Visualizar tempo de render, custo, visualizações estimadas | Baixa |
| **Notificações por email** | Avisar quando vídeo ficar pronto | Média |
| **Suporte a mais idiomas** | Espanhol, inglês, francês além do português | Baixa |

### 🚀 Prioridade Média (diferencia o produto)

| Funcionalidade | Descrição | Complexidade |
|---------------|-----------|--------------|
| **App mobile (React Native/Capacitor)** | Criar vídeos diretamente do celular | Alta |
| **API pública para desenvolvedores** | Outros apps podem gerar vídeos via sua API | Média |
| **Colaboração em equipe** | Vários usuários em uma mesma conta (Business) | Alta |
| **Marketplace de templates** | Usuários vendem/compram roteiros e estilos | Alta |
| **Analytics avançado** | Métricas de desempenho dos vídeos publicados | Média |
| **Integração com mais redes** | Facebook, LinkedIn, Twitter/X, Threads | Média |
| **Processamento em lote** | Gerar 10, 50, 100 vídeos de uma vez | Média |

### 🌟 Prioridade Baixa (inovação)

| Funcionalidade | Descrição | Complexidade |
|---------------|-----------|--------------|
| **Clone de voz personalizada** | Usuário grava voz e IA clona para narração | Alta |
| **Geração de imagens por IA** | Criar imagens próprias com Stable Diffusion/Midjourney API | Média |
| **Legendagem automática em múltiplos idiomas** | Traduzir legendas automaticamente | Média |
| **A/B testing de roteiros** | Testar qual roteiro gera mais engajamento | Alta |
| **Integração com e-commerce** | Vídeos de produtos direto do catálogo | Alta |

---

## 5. Estrutura de Preços Sugerida (MZN)

| Plano | Mensal | Créditos/Vídeos | Recursos |
|-------|--------|-----------------|----------|
| Grátis | 0 | 5/mês | 60s, marca d'água ClipForge |
| Starter | 150 | 30/mês | 120s, sem marca d'água, upload imagens |
| Pro | 350 | 100/mês | 300s, publicação automática, suporte prioritário |
| Business | 750 | Ilimitado | 600s, API acesso, multi-usuário, marca d'água custom |

**Pacotes de créditos avulsos:**
- 10 vídeos: 100 MZN
- 50 vídeos: 400 MZN
- 100 vídeos: 700 MZN

---

## 6. Checklist Pré-Lançamento

- [ ] Chave NVIDIA configurada no `config.toml`
- [ ] Chaves Pexels/Pixabay configuradas (para clipes de vídeo)
- [ ] Backend rodando e acessível via HTTPS
- [ ] Frontend rodando e acessível via HTTPS
- [ ] Banco de dados conectado (PostgreSQL recomendado)
- [ ] Paysuite configurado com chaves reais
- [ ] Webhook do Paysuite testado
- [ ] `.env` não commitado no Git
- [ ] SSL/HTTPS configurado (Let's Encrypt grátis)
- [ ] Backup automático do banco configurado
- [ ] Monitoramento de erro (Sentry ou similar)
- [ ] Termos de uso e política de privacidade
- [ ] Página de preços publicada

---

## 7. Como Lançar (Marketing)

1. **Página de captura simples** (one-page) explicando o que a ClipForge faz
2. **Vídeo demo** gerado pela própria ClipForge (comer o próprio cachorro)
3. **Beta fechado** para 20-50 usuários em Moçambique (M-Pesa/eMola)
4. **Depoimentos** dos primeiros usuários
5. **Divulgação no TikTok/Instagram** mostrando vídeos gerados em menos de 5 minutos
6. **Parceria com criadores de conteúdo** locais para testar e divulgar

---

## 8. Custo Mensal Estimado (Início)

| Serviço | Custo |
|---------|-------|
| Backend (Render/Railway) | $0-7/mês |
| Banco (Supabase/Neon grátis) | $0 |
| Redis (Redis Cloud grátis) | $0 |
| Frontend (Streamlit Cloud grátis) | $0 |
| Domínio (.com ou .co.mz) | $10-15/ano |
| SSL (Let's Encrypt) | $0 |
| **Total inicial** | **~$7/mês + domínio** |

---

## 9. Próximos Passos Imediatos

1. Instale Python 3.10+, uv e FFmpeg na sua máquina
2. Teste localmente: `uv sync` → `uv run python webui/Main.py`
3. Configure o backend: `cd backend && uv sync` → `uv run uvicorn main:app --reload`
4. Crie conta no GitHub e suba o código
5. Crie conta no Render/Railway e faça o deploy do backend
6. Crie conta no Supabase para o banco de dados
7. Cadastre-se no Paysuite e configure as chaves
8. Teste um vídeo completo do início ao fim
9. Anuncie para seus primeiros clientes

---

## 10. Suporte e Expansão

Se precisar de:
- **App mobile nativo** → Posso orientar a build com Capacitor/React Native
- **Mais integrações de pagamento** → Stripe, PayPal, Payoneer, etc.
- **API pública documentada** → Posso gerar documentação OpenAPI/Swagger completa
- **CI/CD automático** → GitHub Actions para deploy automático
- **Monitoramento e alertas** → Sentry, UptimeRobot, LogRocket

Basta me avisar qual funcionalidade quer implementar primeiro.

---

**Produto pronto para lançar. A marca é sua. Boas vendas!** ⚡