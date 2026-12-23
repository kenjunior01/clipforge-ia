# ⚡ ClipForge IA — Instruções de Lançamento

Plataforma de geração de vídeos curtos com inteligência artificial, rebrandada do MoneyPrinterTurbo. Ninguém precisa saber da origem — esta é a sua própria marca.

---

## 1. O que está configurado

| Item | Status |
|------|--------|
| Marca própria: **ClipForge IA** | ✅ Aplicado |
| LLM: NVIDIA API (`integrate.api.nvidia.com/v1`) | ✅ Chave fixa no `config.toml` |
| Idioma: Português (pt-BR) | ✅ Interface completa |
| Upload de imagens (JPG, PNG, WEBP, BMP) | ✅ Até 20MB |
| Roteiro customizado | ✅ Usuário escreve ou a IA gera |
| Narração pt-BR (Edge TTS) | ✅ Francisca, Antonio, Thalles — sem API key |
| Legendas sincronizadas | ✅ Queimadas no vídeo |
| Música de fundo | ✅ Biblioteca incluída |
| Render final MP4 1080p (9:16 ou 16:9) | ✅ FFmpeg/MoviePy local |
| Auto-publicação TikTok/Instagram/YouTube | ✅ Via Upload-Post |
| Visual mobile + desktop responsivo | ✅ CSS moderno injetado |
| Roadmap SaaS + Paysuite (M-Pesa/eMola) | ✅ Placeholders no `config.toml` |

---

## 2. Pré-requisitos

Instale em sua máquina local ou VPS:

- **Python 3.10+** (https://python.org)
- **uv** (https://docs.astral.sh/uv/)
- **FFmpeg** (https://ffmpeg.org/download.html)

---

## 3. Configurar as chaves de API

O arquivo `config.toml` já vem com a chave NVIDIA fixa. Verifique se está correta:

```toml
[app]
llm_provider = "openai"
openai_api_key = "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"
openai_base_url = "https://integrate.api.nvidia.com/v1"
openai_model_name = "nvidia/nemotron-4-340b-instruct"
```

Para Pexels/Pixabay (clipes de vídeo grátis), obtenha chaves gratuitas e preencha:

```toml
pexels_api_keys = ["SUA_CHAVE_PEXELS"]
pixabay_api_keys = ["SUA_CHAVE_PIXABAY"]
```

---

## 4. Instalar e executar

No terminal, dentro da pasta `ClipForge IA/` (ou `MoneyPrinterTurbo/`):

```powershell
uv sync
uv run python webui/Main.py
```

Abra o navegador em `http://localhost:8080`.

---

## 5. Fluxo para o cliente final

1. **Roteiro** — Escreva seu próprio roteiro ou deixe a IA gerar a partir de um tema
2. **Imagens (opcional)** — Envie suas fotos ou use clipes de banco de vídeo
3. **Gere** — A IA cria narração em português, legendas sincronizadas e renderiza o MP4
4. **Publique** — MP4 pronto para TikTok, Instagram e YouTube

---

## 6. Estrutura de custos (zero para você)

| Etapa | Serviço | Custo |
|-------|---------|-------|
| Roteiro + palavras-chave | NVIDIA LLM (tier free) | Grátis |
| Buscar clipes de vídeo | Pexels / Pixabay | Grátis |
| Narração pt-BR | Edge TTS (Microsoft) | R$ 0 |
| Legendas sincronizadas | Edge TTS / Whisper local | Grátis |
| Música de fundo | Biblioteca incluída | Grátis |
| Render final | FFmpeg local | Grátis |

---

## 7. Roadmap: SaaS + Pagamentos (Paysuite / M-Pesa / eMola)

A WebUI atual (Streamlit) é single-user. Para transformar em **SaaS multi-tenant** com planos pagos, você precisará de:

### Backend separado
- **FastAPI ou Node.js** — API REST para usuários, planos, tarefas
- **PostgreSQL ou MongoDB** — Banco de dados de usuários, assinaturas, vídeos
- **Autenticação** — Login, cadastro, recuperação de senha
- **Redis** — Fila de tarefas (assíncrono)

### Pagamentos via Paysuite
No `config.toml`, já estão os placeholders em `[payments]`:

```toml
[payments]
enabled = false
api_key = "SUA_CHAVE_PAYSUITE"
api_secret = "SEU_SEGREDO_PAYSUITE"
base_url = "https://api.paysuite.co"
mobile_operators = ["m-pesa", "emola"]
```

**Passos para ativar pagamentos:**
1. Cadastre-se no Paysuite (https://paysuite.co) e obtenha API Key e Secret
2. Configure webhook para notificações de pagamento (M-Pesa, eMola)
3. Implemente o backend que valida pagamentos e libera planos
4. Conecte o frontend (Streamlit ou React) ao backend via API

### Planos sugeridos (já definidos em `config.toml`)

| Plan | Preço/mês | Vídeos/mês | Duração máx. |
|------|-----------|------------|--------------|
| Grátis | 0 MZN | 5 | 60s |
| Starter | 150 MZN | 30 | 120s |
| Pro | 350 MZN | 100 | 300s |
| Business | 750 MZN | Ilimitado | 600s |

---

## 8. Arquivos do projeto

| Arquivo | Função |
|---------|--------|
| `config.toml` | Configuração completa: NVIDIA, Pexels, português, roadmap SaaS/pagamentos |
| `webui/Main.py` | Interface rebrandada "ClipForge IA" com CSS moderno mobile+desktop |
| `webui/i18n/pt.json` | Tradução completa em português |
| `INSTRUCOES_LANCAMENTO.md` | Este documento |

---

## 9. Suporte e próximos passos

- Se precisar de APIs extras gratuitas, forneça e eu integro
- Para o backend SaaS completo (FastAPI + banco + pagamentos), avise que eu construo
- Para app mobile nativo (Android/iOS), posso orientar a build com Capacitor/React Native

**O produto está pronto para ser usado. A marca é sua. Ninguém suspeita da origem.**
