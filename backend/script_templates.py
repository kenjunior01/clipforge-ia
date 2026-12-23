# ClipForge IA — Templates de Roteiro por Nicho
from typing import List, Dict
from pydantic import BaseModel


class ScriptTemplate(BaseModel):
    id: str
    name: str
    niche: str
    description: str
    subject_placeholder: str
    script_structure: List[str]  # Partes do roteiro
    estimated_duration: int  # segundos
    target_platform: str  # tiktok, instagram, youtube, shorts


SCRIPT_TEMPLATES: List[ScriptTemplate] = [
    ScriptTemplate(
        id="vendas-produto",
        name="Venda de Produto",
        niche="vendas",
        description="Roteiro focado em converter espectadores em compradores",
        subject_placeholder="Nome do seu produto",
        script_structure=[
            "Gancho: problema do cliente",
            "Apresentação da solução (seu produto)",
            "Benefícios principais (3 pontos)",
            "Prova social ou depoimento",
            "Oferta especial com urgência",
            "Call to Action claro",
        ],
        estimated_duration=60,
        target_platform="tiktok",
    ),
    ScriptTemplate(
        id="dica-educativa",
        name="Dica Educativa",
        niche="educacao",
        description="Roteiro para ensinar algo rápido e valioso",
        subject_placeholder="O tema da sua dica",
        script_structure=[
            "Gancho: o que você vai aprender",
            "Contexto rápido (por que é importante)",
            "Passo a passo (3-5 passos)",
            "Erro comum a evitar",
            "Resumo e chamada para ação",
        ],
        estimated_duration=45,
        target_platform="instagram_reels",
    ),
    ScriptTemplate(
        id="tour-imovel",
        name="Tour de Imóvel",
        niche="imoveis",
        description="Roteiro para corretores apresentarem imóveis",
        subject_placeholder="Endereço ou tipo do imóvel",
        script_structure=[
            "Gancho: destaque principal do imóvel",
            "Exterior e localização",
            "Sala e cozinha",
            "Quartos e suítes",
            "Banheiros e vagas",
            "Valor e contato para visita",
        ],
        estimated_duration=90,
        target_platform="youtube_shorts",
    ),
    ScriptTemplate(
        id="receita-rapida",
        name="Receita Rápida",
        niche="comida",
        description="Roteiro para receitas de comida em menos de 60 segundos",
        subject_placeholder="Nome da receita",
        script_structure=[
            "Gancho: prato finalizado e apetitoso",
            "Ingredientes principais (lista rápida)",
            "Modo de preparo (passos visuais)",
            "Dica do chef",
            "Resultado final e call to action",
        ],
        estimated_duration=45,
        target_platform="tiktok",
    ),
    ScriptTemplate(
        id="motivacao-diaria",
        name="Motivação Diária",
        niche="desenvolvimento",
        description="Roteiro de conteúdo motivacional para engajar a audiência",
        subject_placeholder="Tema da motivação",
        script_structure=[
            "Gancho: pergunta provocativa",
            "História curta ou exemplo",
            "Lição principal",
            "Reflexão para o dia",
            "Call to action: compartilhe",
        ],
        estimated_duration=40,
        target_platform="instagram_reels",
    ),
    ScriptTemplate(
        id="review-tech",
        name="Review de Tecnologia",
        niche="tecnologia",
        description="Roteiro para análise de gadgets e apps",
        subject_placeholder="Nome do produto/app",
        script_structure=[
            "Gancho: o que este produto promete",
            "Primeira impressão (design, embalagem)",
            "Pontos positivos (prós)",
            "Pontos negativos (contras)",
            "Veredito: vale a pena?",
            "Link na bio para comprar",
        ],
        estimated_duration=75,
        target_platform="youtube_shorts",
    ),
    ScriptTemplate(
        id="rotina-fitness",
        name="Rotina Fitness",
        niche="fitness",
        description="Roteiro para exercícios e dicas de saúde",
        subject_placeholder="Tipo de exercício ou objetivo",
        script_structure=[
            "Ganho: resultado que o espectador quer",
            "Aquecimento rápido",
            "Exercício principal (demonstração)",
            "Dica de forma correta",
            "Alongamento e encerramento",
        ],
        estimated_duration=55,
        target_platform="tiktok",
    ),
    ScriptTemplate(
        id="negocio-dicas",
        name="Dicas de Negócio",
        niche="empreendedorismo",
        description="Roteiro para empreendedores compartilharem insights",
        subject_placeholder="Tema do negócio",
        script_structure=[
            "Gancho: erro comum no negócio",
            "Como evitar esse erro",
            "Estratégia que funciona",
            "Exemplo de caso real",
            "Call to action: segue para mais",
        ],
        estimated_duration=50,
        target_platform="instagram_reels",
    ),
]


def get_all_templates() -> List[ScriptTemplate]:
    """Retorna todos os templates disponíveis."""
    return SCRIPT_TEMPLATES


def get_template_by_id(template_id: str) -> ScriptTemplate | None:
    """Retorna um template específico pelo ID."""
    for t in SCRIPT_TEMPLATES:
        if t.id == template_id:
            return t
    return None


def get_templates_by_niche(niche: str) -> List[ScriptTemplate]:
    """Retorna templates filtrados por nicho."""
    return [t for t in SCRIPT_TEMPLATES if t.niche == niche]


def apply_template(template_id: str, custom_subject: str = "") -> Dict:
    """Aplica um template e retorna o roteiro gerado com o assunto customizado."""
    template = get_template_by_id(template_id)
    if not template:
        return {"error": "Template não encontrado"}

    subject = custom_subject or template.subject_placeholder

    # Gera o roteiro baseado na estrutura do template
    script_parts = []
    for i, part in enumerate(template.script_structure, 1):
        script_parts.append(f"{i}. {part}")

    script = f"\n".join(script_parts)

    return {
        "template_id": template.id,
        "template_name": template.name,
        "niche": template.niche,
        "subject": subject,
        "script": script,
        "estimated_duration": template.estimated_duration,
        "target_platform": template.target_platform,
        "structure": template.script_structure,
    }