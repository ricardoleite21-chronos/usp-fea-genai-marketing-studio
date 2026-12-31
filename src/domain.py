"""Validated campaign briefs, content, and brand-policy checks."""

import re
from dataclasses import asdict, dataclass

CHANNELS = ("LinkedIn", "Instagram", "E-mail")
GOALS = ("Geração de leads", "Reconhecimento de marca", "Inscrições")
TONES = ("Consultivo", "Inspirador", "Direto")
BRAND = "Trilha Dados"
CLAIMS = (
    r"emprego\s+garantid[oa]",
    r"garanti[ar]\w*\s+(de\s+)?emprego",
    r"renda\s+garantid[ao]",
    r"100\s*%",
    r"sem\s+risco",
    r"resultado[s]?\s+garantid[oa]s?",
    r"última[s]?\s+vaga[s]?",
    r"oferta\s+expira\s+hoje",
    r"se\s+tornar\s+(um|uma)\s+especialista",
    r"certificad[oa]\s+(pela\s+)?usp",
)
PII = (
    r"(?<!\d)\d{3}[.\s]?\d{3}[.\s]?\d{3}[-\s]?\d{2}(?!\d)",
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b",
    r"(?<!\d)(?:\+55\s*)?\(?\d{2}\)?[\s-]*9?\d{4}[-\s]?\d{4}(?!\d)",
)
MAX_CHARS = {"LinkedIn": 1200, "Instagram": 900, "E-mail": 1300}


def has_pii(text: str) -> bool:
    return any(re.search(pattern, text) for pattern in PII)


@dataclass(frozen=True)
class Brief:
    product: str
    audience: str
    goal: str
    channel: str
    tone: str
    benefit: str
    offer: str
    cta: str
    budget_cents: int

    def __post_init__(self):
        for key in ("product", "audience", "benefit", "offer", "cta"):
            value = getattr(self, key)
            if (
                not isinstance(value, str)
                or not value.strip()
                or len(value) > (120 if key == "cta" else 300)
            ):
                raise ValueError(
                    f"{key}: informe entre 1 e {120 if key == 'cta' else 300} caracteres."
                )
            if has_pii(value):
                raise ValueError(f"{key}: não inclua dados pessoais.")
        if (
            self.channel not in CHANNELS
            or self.goal not in GOALS
            or self.tone not in TONES
        ):
            raise ValueError("Canal, objetivo ou tom inválido.")
        if (
            type(self.budget_cents) is not int
            or not 0 <= self.budget_cents <= 100_000_000
        ):
            raise ValueError("Orçamento inválido (centavos).")

    def as_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class Content:
    headline: str
    body: str
    cta: str
    visual_prompt: str

    def __post_init__(self):
        for key, limit in (
            ("headline", 120),
            ("body", 1600),
            ("cta", 120),
            ("visual_prompt", 1000),
        ):
            value = getattr(self, key)
            if not isinstance(value, str) or not value.strip() or len(value) > limit:
                raise ValueError(
                    f"Conteúdo inválido: {key} (máximo {limit} caracteres)."
                )

    def as_dict(self):
        return asdict(self)


def evaluate(brief: Brief, content: Content) -> dict:
    """Deterministic screening, not a guarantee of truth or legal compliance."""
    all_text = (
        f"{content.headline} {content.body} {content.cta} {content.visual_prompt}"
    )
    flagged = [p for p in CLAIMS if re.search(p, all_text, re.IGNORECASE)]
    rules = {
        "sem_dados_pessoais": not has_pii(all_text),
        "sem_promessas_proibidas": not flagged,
        "limite_canal": len(content.body) <= MAX_CHARS[brief.channel],
        "cta_coerente": content.cta.strip().casefold() == brief.cta.strip().casefold(),
        "marca_presente": BRAND.casefold()
        in (content.headline + " " + content.body).casefold(),
    }
    return {
        "rules": rules,
        "passed": sum(rules.values()),
        "total": len(rules),
        "status": "READY_FOR_REVIEW" if all(rules.values()) else "BLOCKED",
        "flagged_patterns": flagged,
    }


def default_brief(channel: str = "LinkedIn", tone: str = "Consultivo") -> Brief:
    return Brief(
        "Introdução à análise de dados",
        "profissionais adultos em transição de carreira",
        "Geração de leads",
        channel,
        tone,
        "prática de análise com Python e SQL em projetos guiados",
        "aula demonstrativa gratuita",
        "Conheça a aula demonstrativa",
        150_000,
    )
