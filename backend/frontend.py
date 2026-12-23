# ClipForge IA — Aplicação web (HTML único servido em /)
from frontend_css import CSS
from frontend_js import JS


def render_app_html() -> str:
    return (
        """<!doctype html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#0B1411">
<meta name="description" content="ClipForge IA — crie vídeos curtos a partir de roteiros e pague com M-Pesa ou e-Mola.">
<title>ClipForge IA — Estúdio de vídeo</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Sora:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>
"""
        + CSS
        + """
</style>
</head>
<body>
<div id="auth-screen" hidden></div>
<div id="app-screen" hidden>
  <header class="topbar" id="topbar"></header>
  <main class="view" id="view" tabindex="-1"></main>
  <footer class="foot">
    <span>ClipForge IA</span>
    <span>Pagamentos M-Pesa e e-Mola via Paysuite</span>
    <a href="/docs">Documentação da API</a>
    <a href="/health">Estado do serviço</a>
  </footer>
</div>
<div class="toasts" id="toasts" role="status" aria-live="polite"></div>
<script>
"""
        + JS
        + """
</script>
</body>
</html>"""
    )
