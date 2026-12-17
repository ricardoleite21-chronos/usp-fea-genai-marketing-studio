# Governança e revisão humana

## Ciclo de vida da peça

1. Briefing validado, sem dados pessoais.
2. Geração por template (não IA) ou inferência local Qwen.
3. Normalização dos campos controlados: CTA literal, marca e direção de arte.
4. Triagem de cinco critérios: PII detectável, promessas proibidas,
   limite de canal, CTA e marca.
5. READY_FOR_REVIEW ou BLOCKED.
6. Revisão humana: aprovação ou rejeição, justificativa registrada.
7. Exportação PNG/JSON apenas se APPROVED.

Saída original, saída normalizada, provedor/modelo, versão de prompt,
resultado da política e decisões são armazenados em SQLite. Não há
envio de e-mail, publicação em redes sociais, integração com contas ou
execução de ação externa. A imagem-fundo foi gerada por IA durante o
desenvolvimento e a aplicação compõe a peça localmente com Pillow;
ela não chama um modelo texto-para-imagem. O prompt visual é exportável.

Regras são heurísticas e podem produzir falsos positivos ou negativos.
A revisão deve checar fatos da oferta, adequação de linguagem, viés, direitos
de imagem e alegações educacionais. O aplicativo é local e de usuário único,
sem autenticação ou segregação multiusuário. Não o exponha publicamente
sem avaliação de segurança e privacidade. Não introduza dados identificáveis,
sigilosos, listas de leads ou informações do empregador.

A marca Trilha Dados, as campanhas, pessoas-alvo e métricas são fictícias.
A aprovação gravada em creative-example.json é uma simulação de teste
para verificar a exportação, não autorização de uso publicitário real.
