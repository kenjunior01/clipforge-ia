# ClipForge IA — Página de documentação da API (HTML estático gerado a partir do OpenAPI)
from html import escape
from typing import Any, Dict, List

_METHOD_ORDER = ["get", "post", "put", "patch", "delete"]


def _slug(value: str) -> str:
    cleaned = [c if c.isalnum() else "-" for c in value.lower()]
    slug = "".join(cleaned).strip("-")
    while "--" in slug:
        slug = slug.replace("--", "-")
    return slug or "op"


def _schema_type(schema: Dict[str, Any], components: Dict[str, Any]) -> str:
    if "$ref" in schema:
        return schema["$ref"].rsplit("/", 1)[-1]
    if "anyOf" in schema:
        return " | ".join(_schema_type(part, components) for part in schema["anyOf"])
    if schema.get("type") == "array":
        return f"{_schema_type(schema.get('items', {}), components)}[]"
    kind = schema.get("type", "any")
    if kind == "string" and schema.get("format"):
        return f"{kind} ({schema['format']})"
    return kind


def _schema_fields(schema: Dict[str, Any], components: Dict[str, Any]) -> List[str]:
    if "$ref" in schema:
        name = schema["$ref"].rsplit("/", 1)[-1]
        target = components.get(name, {})
        return _schema_fields(target, components)
    properties = schema.get("properties")
    if not isinstance(properties, dict):
        return []
    required = set(schema.get("required", []))
    fields = []
    for field_name, field_schema in properties.items():
        suffix = "" if field_name in required else "?"
        fields.append(f"{field_name}{suffix}: {_schema_type(field_schema, components)}")
    return fields


def _operation_anchor(tag: str, method: str, path: str) -> str:
    return f"op-{_slug(tag)}-{_slug(method)}-{_slug(path)}"


def render_docs_html(spec: Dict[str, Any]) -> str:
    info = spec.get("info", {})
    components = spec.get("components", {}).get("schemas", {})
    tag_descriptions = {tag["name"]: tag.get("description", "") for tag in spec.get("tags", [])}

    groups: Dict[str, List[Dict[str, Any]]] = {}
    for path, operations in spec.get("paths", {}).items():
        for method, operation in operations.items():
            if method not in _METHOD_ORDER:
                continue
            for tag in operation.get("tags", ["default"]) or ["default"]:
                groups.setdefault(tag, []).append(
                    {"method": method, "path": path, "operation": operation}
                )

    order = [tag["name"] for tag in spec.get("tags", []) if tag["name"] in groups]
    order += [tag for tag in groups if tag not in order]

    nav_links = []
    sections = []
    for tag in order:
        tag_description = tag_descriptions.get(tag, "")
        nav_links.append(
            f'<li><a href="#tag-{escape(_slug(tag))}">{escape(tag)}</a></li>'
        )
        rows = []
        for entry in groups[tag]:
            method = entry["method"]
            path = entry["path"]
            operation = entry["operation"]
            anchor = _operation_anchor(tag, method, path)
            summary = operation.get("summary") or operation.get("description") or ""
            rows.append(
                f"""<details class="op" id="{escape(anchor)}">
  <summary>
    <span class="method method-{escape(method)}">{escape(method.upper())}</span>
    <code class="path">{escape(path)}</code>
    <span class="summary">{escape(summary)}</span>
  </summary>
  <div class="op-body">{_render_operation(operation, components)}</div>
</details>"""
            )
        description_html = (
            f'<p class="tag-desc">{escape(tag_description)}</p>' if tag_description else ""
        )
        sections.append(
            f"""<section class="tag" aria-labelledby="tag-{escape(_slug(tag))}">
  <h2 id="tag-{escape(_slug(tag))}">{escape(tag)}</h2>
  {description_html}
  {"".join(rows)}
</section>"""
        )

    title = escape(str(info.get("title", "API")))
    version = escape(str(info.get("version", "")))
    description = escape(str(info.get("description", "")))

    return f"""<!doctype html>
<html lang="pt">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — Documentação da API</title>
<style>
  :root {{ color-scheme: light; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: #F3F5F4; color: #101820;
         font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", sans-serif;
         line-height: 1.55; }}
  header {{ background: #101820; color: #F3F5F4; padding: 28px 20px; }}
  header .wrap, main {{ width: min(100%, 980px); margin: 0 auto; }}
  header h1 {{ margin: 0 0 6px; font-size: 24px; letter-spacing: -0.01em; }}
  header p {{ margin: 0 0 14px; color: #C8D1CC; font-size: 15px; max-width: 70ch; }}
  header a {{ color: #7FD6C2; font-size: 14px; font-weight: 600; text-decoration: none; }}
  header a:hover {{ text-decoration: underline; }}
  header .version {{ display: inline-block; margin-left: 8px; font-size: 13px;
                     color: #C8D1CC; }}
  main {{ display: grid; grid-template-columns: 200px 1fr; gap: 28px; padding: 24px 20px 64px; }}
  nav {{ position: sticky; top: 16px; align-self: start; }}
  nav h2 {{ font-size: 12px; text-transform: uppercase; letter-spacing: 0.08em;
            color: #5B6770; margin: 0 0 8px; }}
  nav ul {{ list-style: none; margin: 0; padding: 0; display: grid; gap: 4px; }}
  nav a {{ color: #101820; text-decoration: none; font-size: 14px; padding: 4px 8px;
           border-radius: 6px; display: block; }}
  nav a:hover {{ background: #E4EAE7; }}
  section.tag {{ margin-bottom: 32px; }}
  section.tag h2 {{ font-size: 19px; margin: 0 0 4px; }}
  .tag-desc {{ margin: 0 0 12px; color: #47525C; font-size: 14px; }}
  details.op {{ background: #FFFFFF; border: 1px solid #DDE3E0; border-radius: 10px;
               margin-bottom: 8px; overflow: hidden; }}
  details.op summary {{ display: flex; align-items: baseline; gap: 10px; padding: 10px 14px;
                       cursor: pointer; list-style: none; }}
  details.op summary::-webkit-details-marker {{ display: none; }}
  details.op summary:hover {{ background: #F7F9F8; }}
  .method {{ flex: none; font-size: 11px; font-weight: 700; letter-spacing: 0.04em;
            padding: 2px 7px; border-radius: 5px; color: #FFFFFF; background: #5B6770; }}
  .method-get {{ background: #0E7C66; }}
  .method-post {{ background: #1F5FA8; }}
  .method-put, .method-patch {{ background: #A66A12; }}
  .method-delete {{ background: #A83232; }}
  .path {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13.5px;
          color: #101820; }}
  .summary {{ color: #47525C; font-size: 14px; }}
  .op-body {{ border-top: 1px solid #E7ECE9; padding: 12px 14px 14px; }}
  .op-body p {{ margin: 0 0 10px; font-size: 14px; color: #33404A; }}
  .op-body h4 {{ margin: 14px 0 6px; font-size: 12px; text-transform: uppercase;
                letter-spacing: 0.06em; color: #5B6770; }}
  .op-body ul {{ margin: 0; padding-left: 18px; font-size: 14px; }}
  .op-body code {{ font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; }}
  .muted {{ color: #5B6770; font-size: 13px; }}
  @media (max-width: 720px) {{
    main {{ grid-template-columns: 1fr; }}
    nav {{ position: static; }}
  }}
</style>
</head>
<body>
<header>
  <div class="wrap">
    <h1>{title}<span class="version">v{version}</span></h1>
    <p>{description}</p>
    <a href="/">Abrir aplicação</a> · <a href="/openapi.json">OpenAPI JSON</a> · <a href="/health">Health check</a>
  </div>
</header>
<main>
  <nav aria-label="Secções da API">
    <h2>Secções</h2>
    <ul>{"".join(nav_links)}</ul>
  </nav>
  <div>
    {"".join(sections) or '<p class="muted">Sem endpoints definidos.</p>'}
  </div>
</main>
</body>
</html>"""


def _render_operation(operation: Dict[str, Any], components: Dict[str, Any]) -> str:
    parts = []

    description = operation.get("description")
    if description and description != operation.get("summary"):
        parts.append(f"<p>{escape(str(description))}</p>")

    parameters = operation.get("parameters", [])
    if parameters:
        items = []
        for param in parameters:
            required = "obrigatório" if param.get("required") else "opcional"
            param_schema = param.get("schema", {})
            items.append(
                "<li><code>{name}</code> ({location}, {required}) — {type}</li>".format(
                    name=escape(str(param.get("name", ""))),
                    location=escape(str(param.get("in", ""))),
                    required=required,
                    type=escape(_schema_type(param_schema, components)),
                )
            )
        parts.append(f"<h4>Parâmetros</h4><ul>{''.join(items)}</ul>")

    request_body = operation.get("requestBody")
    if request_body:
        for content_type, media in request_body.get("content", {}).items():
            body_schema = media.get("schema", {})
            fields = _schema_fields(body_schema, components)
            type_name = escape(_schema_type(body_schema, components))
            fields_html = (
                "<ul>"
                + "".join(f"<li><code>{escape(field)}</code></li>" for field in fields)
                + "</ul>"
                if fields
                else ""
            )
            parts.append(
                f"<h4>Corpo ({escape(content_type)}) — {type_name}</h4>{fields_html}"
            )

    responses = operation.get("responses", {})
    if responses:
        items = []
        for status, response in responses.items():
            response_description = str(response.get("description", ""))
            status_text = "erro " if str(status).startswith(("4", "5")) else ""
            items.append(
                f"<li><code>{escape(str(status))}</code> ({status_text}resposta) — "
                f"{escape(response_description)}</li>"
            )
        parts.append(f"<h4>Respostas</h4><ul>{''.join(items)}</ul>")

    return "".join(parts) or '<p class="muted">Sem detalhes adicionais.</p>'
