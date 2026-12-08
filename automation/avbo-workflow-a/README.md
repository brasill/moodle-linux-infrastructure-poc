<a id="readme-top"></a>

<p align="center">
  <img src="docs/banner-avbo-workflow-a.png" alt="Banner do projeto AVBO — Workflow A · DeepSeek (Blindado v2)" width="100%">
</p>

<h1 align="center">🛡️ AVBO · Workflow A — DeepSeek (Blindado v2)</h1>

<p align="center">
  <b>Triagem ontológica · Reuso de lemas · Engenharia de prompt · Guarda anti-contaminação</b><br>
  Um pipeline n8n que decide, <i>antes de gastar</i>, o que merece virar ilustração —<br>
  com FinOps, determinismo, idempotência, validação de saída e resiliência a falhas de LLM desde o desenho.
</p>

<p align="center">
  <a href="https://n8n.io/"><img alt="n8n Self-Hosted" src="https://img.shields.io/badge/n8n-Self--Hosted-EA4B71?style=for-the-badge&logo=n8n&logoColor=white"></a>
  <a href="https://api-docs.deepseek.com/"><img alt="DeepSeek API deepseek-chat" src="https://img.shields.io/badge/DeepSeek_API-deepseek--chat-4D6BFE?style=for-the-badge&logo=deepseek&logoColor=white"></a>
  <a href="https://developers.google.com/workspace/sheets/api/reference/rest"><img alt="Google Sheets" src="https://img.shields.io/badge/Google_Sheets-Matriz_Lexical-34A853?style=for-the-badge&logo=googlesheets&logoColor=white"></a>
  <a href="https://developer.mozilla.org/pt-BR/docs/Web/JavaScript"><img alt="JavaScript ES6+" src="https://img.shields.io/badge/JavaScript-ES6%2B-323330?style=for-the-badge&logo=javascript&logoColor=white"></a>
  <a href="#blindagem"><img alt="Status: Blindado v2" src="https://img.shields.io/badge/Status-Blindado_v2-2EA043?style=for-the-badge&logo=letsencrypt&logoColor=white"></a>
  <a href="#licenca"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-1F6FEB?style=for-the-badge&logo=opensourceinitiative&logoColor=white"></a>
</p>

<p align="center">
  <a href="#visao-geral">Visão geral</a> ·
  <a href="#adrs">Decisões de arquitetura</a> ·
  <a href="#no-a-no">Nó a nó</a> ·
  <a href="#blindagem">Blindagem</a> ·
  <a href="#como-replicar">Como replicar</a>
</p>

---

<a id="sumario"></a>
## 📑 Sumário

1. [🧭 Visão Geral e Arquitetura do Fluxo](#visao-geral) — o que é, quanto custa cada rota e como o fluxo se comporta
2. [🧠 Decisões de Arquitetura (ADRs)](#adrs) — o *porquê* de cada escolha de engenharia
3. [🗃️ Esquema de Dados](#esquema-de-dados) — colunas da matriz e máquina de estados de `STATUS`
4. [🔬 Documentação Nó a Nó](#no-a-no) — os 15 nós do workflow, na ordem de execução
   - [Etapa 1 · Ingestão de memória e fila (pré-loop)](#etapa-1) — Nós 01 a 05
   - [Etapa 2 · Controle de iteração e roteamento ontológico](#etapa-2) — Nós 06 e 07
   - [Etapa 3A · Ramo Aprovado (engenharia de prompt via DeepSeek)](#etapa-3a) — Nós 08 a 11
   - [Etapa 3B · Ramo Derivado (reuso de lemas sem custo de API)](#etapa-3b) — Nós 12 e 13
   - [Etapa 3C · Ramo Fallback (descarte controlado)](#etapa-3c) — Nó 14
   - [Etapa 4 · Convergência e controle de taxa](#etapa-4) — Nó 15
5. [🛡️ Arquitetura de Blindagem, Boas Práticas e Segurança](#blindagem)
6. [🚀 Como Replicar / Pré-requisitos](#como-replicar)
7. [🗺️ Roadmap — Próxima Etapa](#roadmap)
8. [📚 Referências Técnicas e Links Oficiais](#referencias)
9. [📄 Contribuindo e Licença](#licenca)

---

<a id="visao-geral"></a>
## 🧭 1. Visão Geral e Arquitetura do Fluxo

O **AVBO** (*Ancoragem Visual de Blocos Ortográficos*) é um projeto EdTech de **dicionário visual** que apoia o ensino de Língua Portuguesa a estudantes surdos por meio de ilustrações vetoriais geradas com IA. A automação roda no **n8n**: uma base lexical estruturada no Google Sheets — `AVBO_Matriz_Pronta_N8N` — é transformada em **prompts padronizados** para ilustrações vetoriais educacionais minimalistas.

O **Workflow A (v2)** é a etapa de **triagem ontológica, reuso de lemas, engenharia de prompt via API DeepSeek e validação anti-contaminação**. Antes de gerar qualquer prompt para o Workflow B, o fluxo filtra palavras fora do escopo visual, reaproveita lemas já gerados, envia o contexto completo (`PROMPT_BLINDADO`) à DeepSeek e valida o objeto extraído contra regras de isolamento visual (`g_validarObjeto`)[cite: 5].

<p align="center">
  <img src="docs/images/workflow-a/00_overview_lista-workflows.jpg" alt="Painel Overview do n8n listando o AVBO - Workflow A - DeepSeek (Blindado) e o AVBO - Workflow B - Recraft" width="95%">
  <br>
  <sub><b>Figura 1</b> — Painel <i>Overview</i> do n8n: listagem de workflows AVBO.</sub>
</p>

<p align="center">
  <img src="docs/images/workflow-a/01_wfa_canvas-completo.jpg" alt="Canvas completo do Workflow A: gatilho manual, leitura e indexação de lemas, fila pendente, Loop Over Items, roteador Guilhotina com 3 ramos e Wait de retorno" width="95%">
  <br>
  <sub><b>Figura 2</b> — Canvas completo: gatilho manual → leitura/indexação de lemas → fila pendente → <code>Loop Over Items</code> → roteador <code>Guilhotina</code> (3 ramos) → <code>Wait</code> de retorno ao loop.</sub>
</p>

<div align="center">

| **15** | **3** | **≤ 400** | **45 s** | **2 s** |
|:---:|:---:|:---:|:---:|:---:|
| nós | rotas mutuamente exclusivas | itens por execução (teto) | timeout da chamada à LLM | pausa por volta do loop |

</div>

### ⚡ O fluxo em 30 segundos

1. **Memória** — uma leitura da matriz alimenta um *mapa de lemas* (`O(1)`) em RAM apenas com itens em `STATUS = GERADO` que possuam `ID_IMAGEM` e `NOME_ARQUIVO` ou `PROMPT_FINAL`[cite: 5].
2. **Fila** — um filtro em JavaScript (`Code in JavaScript1`) seleciona `PENDENTE`, `AGUARDANDO_PROMPT` e `AGUARDANDO_LEMA` (quando a `FORMA_CANÔNICA` consta no mapa), respeitando `row_number >= 2` e teto de **400 itens por execução**[cite: 5].
3. **Loop** — `Loop Over Items` entrega um item por vez e persiste o resultado antes da próxima iteração[cite: 5].
4. **Guilhotina** — roteamento mutuamente exclusivo em três saídas: **Derivado** (reuso sem chamada à LLM), **Aprovado** (monta `PROMPT_BLINDADO`, consulta a DeepSeek e valida com `g_validarObjeto`) e **Fallback** (`NAO_APLICAVEL`)[cite: 5].
5. **Wait (2 s)** — os três ramos convergem no nó `Wait` e retornam ao `Loop Over Items`[cite: 5].

### 💰 Custo por rota (FinOps na prática)

| Rota | Quando acontece | Chamadas à DeepSeek | Escritas no Sheets | Saída de `STATUS` |
|---|---|:---:|:---:|---|
| ♻️ **Derivado** | `STATUS = AGUARDANDO_LEMA` e `FORMA_CANÔNICA` existe no mapa | **0** | 1 | `GERADO` (ou `AGUARDANDO_LEMA` se não casar) |
| ✅ **Aprovado** | Categoria concreta, sentido não conotativo e registro ≠ `Gíria` / `Chulo` | **1** | 1 | `PRONTO_PARA_GERAR`, `NAO_APLICAVEL` (`null`) ou `REVISAR_PROMPT` |
| 🗑️ **Fallback** | Fora das regras de `Derivado` e `Aprovado` | **0** | 1 | `NAO_APLICAVEL` |

### 🏛️ Pilares de engenharia

| Pilar | Como é implementado | Onde |
|---|---|---|
| 💰 **FinOps** | Triagem *antes* da LLM; derivados herdam arte e prompt; teto de 400 itens por execução | `Guilhotina`, `Montar Mapa de Lemas`, `Copiar do Lema`, `Code in JavaScript1` |
| 🎯 **Determinismo** | Elegibilidade, roteamento, guarda `g_validarObjeto` e Template v2 em código/expressão | `Code in JavaScript1`, `Guilhotina`, `Code in JavaScript` |
| ♻️ **Idempotência** | Escritas por `row_number`; estados terminais; reprocessamento controlado | `Salvar Prompt Pronto`, `Salvar Cópia`, `Descartar Lixo`, `Copiar do Lema` |
| 🛡️ **Resiliência** | *Retry* automático, *timeout* de 45 s, parser com `try/catch`, isolamento de falhas de leitura em `REVISAR_PROMPT` | `API DeepSeek`, `Code in JavaScript`, nós `Update Row` |
| 🔐 **Governança de dados** | Gatilho manual, credenciais no cofre do n8n, escrita mínima por nó, descarte auditável | `When clicking 'Execute workflow'`, credenciais, `Descartar Lixo` |
| 🚦 **Proteção de limites de API** | `Wait` de 2 s por volta, execução unitária no loop e teto de lote | `Loop Over Items`, `Wait`, `Code in JavaScript1` |

### 🗺️ Diagrama do fluxo

```mermaid
flowchart TD
    subgraph S1["ETAPA 1 · Ingestão de memória e fila (pré-loop)"]
        T(["▶️ Manual Trigger<br/>When clicking 'Execute workflow'"])
        N02["📥 Buscar Lemas Já Gerados<br/>Google Sheets"]
        N03["🧠 Montar Mapa de Lemas<br/>Code · índice em RAM"]
        N04["📥 Buscar Fila Pendente<br/>Google Sheets"]
        N05["🔎 Code in JavaScript1<br/>elegibilidade + teto de 400"]
        T --> N02 --> N03 --> N04 --> N05
    end

    subgraph S2["ETAPA 2 · Iteração e roteamento ontológico"]
        L{{"🔁 Loop Over Items<br/>1 item por volta"}}
        G{"🪓 Guilhotina<br/>Switch · Rules"}
        L -->|"loop"| G
    end

    N05 --> L
    L -->|"done"| FIM(["🏁 Fim da execução"])

    subgraph S3A["ETAPA 3A · Ramo Aprovado — engenharia de prompt"]
        N08["✍️ Montar Payload DeepSeek<br/>PROMPT_BLINDADO"]
        N09["🤖 API DeepSeek<br/>POST · retry · timeout 45 s"]
        N10["🧪 Code in JavaScript<br/>parser + g_validarObjeto + template v2"]
        N11["💾 Salvar Prompt Pronto<br/>Update Row · row_number"]
        N08 --> N09 --> N10 --> N11
    end

    subgraph S3B["ETAPA 3B · Ramo Derivado — reuso de lemas"]
        N12["♻️ Copiar do Lema<br/>ID_IMAGEM · NOME_ARQUIVO · PROMPT_FINAL"]
        N13["💾 Salvar Cópia<br/>Update Row · row_number"]
        N12 --> N13
    end

    subgraph S3C["ETAPA 3C · Ramo Fallback — descarte controlado"]
        N14["🗑️ Descartar Lixo<br/>Update Row · STATUS = NAO_APLICAVEL"]
    end

    G -->|"① Derivado<br/>STATUS = AGUARDANDO_LEMA"| N12
    G -->|"② Aprovado<br/>concreto · literal · não gíria/chulo"| N08
    G -->|"③ Fallback<br/>demais casos"| N14

    N15(["⏱️ Wait (2 s)<br/>After Time Interval"])
    N11 --> N15
    N13 --> N15
    N14 --> N15
    N15 -->|"próxima volta"| L
```

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="adrs"></a>
## 🧠 2. Decisões de Arquitetura (ADRs)

| ADR | Decisão | Pilares |
|---|---|---|
| [ADR-01](#adr-01) | Indexar lemas em memória antes do loop | 💰 FinOps · 🎯 Determinismo |
| [ADR-02](#adr-02) | Ler a aba inteira e filtrar em JavaScript | 🎯 Determinismo · ♻️ Idempotência · 🛡️ Resiliência |
| [ADR-03](#adr-03) | Posicionar a `Guilhotina` antes da API DeepSeek | 💰 FinOps · 🎯 Determinismo |
| [ADR-04](#adr-04) | Extrair objeto concreto via DeepSeek e montar o Template v2 em código | 🎯 Determinismo · 💰 FinOps |
| [ADR-05](#adr-05) | Proteger o parser com `try/catch`, isolar falhas em `REVISAR_PROMPT` e validar com `g_validarObjeto` | 🛡️ Resiliência · 🎯 Determinismo |
| [ADR-06](#adr-06) | `row_number` como chave de atualização e `Wait` de 2 segundos | ♻️ Idempotência · 🚦 Limites de API |

<a id="adr-01"></a>
### ADR-01 · Indexar lemas em memória antes do loop (`Montar Mapa de Lemas`)

> **Status:** ✅ Aceita · **Pilares:** 💰 FinOps · 🎯 Determinismo

- **Contexto.** Palavras derivadas devem reaproveitar `ID_IMAGEM`, `NOME_ARQUIVO` e `PROMPT_FINAL` da `PALAVRA` canônica correspondente.
- **Decisão.** Uma leitura (`Buscar Lemas Já Gerados`) alimenta o objeto `mapa` em memória antes do loop, indexando itens com `STATUS === 'GERADO'`, `ID_IMAGEM` válido e `NOME_ARQUIVO` ou `PROMPT_FINAL` preenchido.
- **Racional.** Evita consultas repetidas à planilha dentro do loop e reaproveita a ilustração e o prompt do lema sem custo adicional de LLM.
- **Consequências.** ✅ Reuso sem custo de API; ✅ coerência entre lema e derivados. ⚠️ Reflete o estado dos lemas no início da execução.

<a id="adr-02"></a>
### ADR-02 · Ler a aba inteira e filtrar em JavaScript (`Code in JavaScript1`)

> **Status:** ✅ Aceita · **Pilares:** 🎯 Determinismo · ♻️ Idempotência · 🛡️ Resiliência

- **Contexto.** A seleção da fila combina estados (`PENDENTE`, `AGUARDANDO_PROMPT`) com dependência condicional do mapa de lemas (`AGUARDANDO_LEMA` com `FORMA_CANÔNICA` presente em `mapaLemas`), exigindo também ignorar linhas inválidas/cabeçalho (`rn < 2`) e limitar o lote (`MAX_PROMPTS_POR_EXECUCAO = 400`).
- **Decisão.** `Buscar Fila Pendente` lê `Sheet1` e `Code in JavaScript1` aplica o filtro e o limite de 400 itens.
- **Racional.** Centraliza a regra de elegibilidade em um único ponto e impõe teto de lote por execução.
- **Consequências.** ✅ Critério explícito e versionável; ✅ teto de lote por rodada. ⚠️ Ajustes de critério ou teto exigem edição do código do nó.

<a id="adr-03"></a>
### ADR-03 · Posicionar a `Guilhotina` antes da API DeepSeek

> **Status:** ✅ Aceita · **Pilares:** 💰 FinOps · 🎯 Determinismo

- **Contexto.** Nem toda entrada lexical deve gerar prompt ou imagem.
- **Decisão.** O nó `Switch` (`Guilhotina`) avalia primeiro `STATUS === 'AGUARDANDO_LEMA'` (`Derivado`), depois `CATEGORIA_ONTOLOGICA` dentro de `["Objeto","Animal","Alimento","Material/Substância","Vestuário","Transporte","Vegetal"]` com `TIPO_SENTIDO !== 'Conotativo'`, `REGISTRO !== 'Gíria'` e `REGISTRO !== 'Chulo'` (`Aprovado`), enviando o restante para a saída de fallback (`extra` → `Descartar Lixo`).
- **Racional.** Bloqueia itens fora do escopo visual antes de montar payload ou chamar a API DeepSeek.
- **Consequências.** ✅ Redução de chamadas à API e de geração de itens não ilustráveis. ⚠️ Itens marcados como `NAO_APLICAVEL` exigem alteração manual de `STATUS` na planilha caso precisem ser reavaliados.

<a id="adr-04"></a>
### ADR-04 · Extrair objeto concreto via DeepSeek e aplicar o Template v2 em código

> **Status:** ✅ Aceita · **Pilares:** 🎯 Determinismo · 💰 FinOps

- **Contexto.** Delegar integralmente a redação do prompt final a uma LLM aumenta a variabilidade de estilo e o risco de incluir elementos indesejados.
- **Decisão.** A DeepSeek recebe `PROMPT_BLINDADO` com `response_format: { "type": "json_object" }` e `temperature: 0.2` para retornar `{"objeto": "..."}` (ou `null`), e o nó `Code in JavaScript` formata a saída final com o Template v2:
  `A flat vector illustration of <objeto>. Professional visual-dictionary style with accurate real-world proportions, clean even outlines and solid flat natural colors. Single centered object on a plain pure white background, no gradients, no textures, no shadow, no text.`
- **Racional.** Separa a interpretação lexical da padronização visual do prompt final.
- **Consequências.** ✅ Padronização textual do prompt final; ✅ controle explícito de formato.

<a id="adr-05"></a>
### ADR-05 · Proteger o parser com `try/catch`, isolar falhas em `REVISAR_PROMPT` e validar com `g_validarObjeto`

> **Status:** ✅ Aceita · **Pilares:** 🛡️ Resiliência · 🎯 Determinismo

- **Contexto.** Respostas da API podem vir envoltas em markdown, malformadas ou conter termos que violam as regras de objeto isolado sem cenário/pessoa/ação/texto indesejado.
- **Decisão.** O nó `Code in JavaScript` remove blocos ```` ```json ````/```` ``` ````, faz `JSON.parse` dentro de `try/catch`, grava `STATUS = 'REVISAR_PROMPT'` quando a leitura falha ou quando `g_validarObjeto` aponta problemas, grava `STATUS = 'NAO_APLICAVEL'` apenas quando o modelo retorna `null` / `'null'` / `'n/a'`, e grava `STATUS = 'PRONTO_PARA_GERAR'` quando aprovado.
- **Racional.** Impede que uma resposta ilegível ou contaminada seja descartada silenciosamente como `NAO_APLICAVEL` ou avance contaminada para o Workflow B.
- **Consequências.** ✅ Falhas de formato e restrições visuais ficam rastreáveis em `REVISAR_PROMPT` com o motivo em `PROMPT_FINAL`. ⚠️ Itens em `REVISAR_PROMPT` requerem revisão antes de nova geração.

<a id="adr-06"></a>
### ADR-06 · `row_number` como chave de atualização e `Wait` de 2 segundos

> **Status:** ✅ Aceita · **Pilares:** ♻️ Idempotência · 🚦 Limites de API

- **Contexto.** Atualizações na planilha precisam atingir exatamente a linha correspondente e respeitar limites de requisições/ritmo entre iterações.
- **Decisão.** Os nós de escrita (`Salvar Prompt Pronto`, `Salvar Cópia`, `Descartar Lixo`) usam `matchingColumns: ["row_number"]` com `retryOnFail: true`, e o nó `Wait` pausa por `2` unidades entre as voltas do loop.
- **Racional.** Evita sobrescrita ambígua por palavra e reduz picos consecutivos de escrita/chamadas no loop.
- **Consequências.** ✅ Atualização direcionada por linha. ⚠️ Lotes grandes levam tempo proporcional ao número de itens vezes o intervalo do loop.

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="esquema-de-dados"></a>
## 🗃️ 3. Esquema de Dados

Planilha **`AVBO_Matriz_Pronta_N8N`** — aba **`Sheet1`**.

> [!IMPORTANT]
> Mantenha os nomes exatos das colunas (incluindo acentuação em `FORMA_CANÔNICA`, `GÊNERO`, `ACEPÇÃO` e `DEFINIÇÃO`) compatíveis com as expressões e códigos dos nós.

<a id="colunas"></a>
### 3.1 Colunas utilizadas pelo fluxo

| Coluna | Papel | Lida por | Escrita por |
|---|---|---|---|
| `row_number` | Chave física da linha | `Code in JavaScript1`, nós `Update Row` | — |
| `PALAVRA` | Vocábulo / chave do mapa de lemas | `Montar Mapa de Lemas`, `Montar Payload DeepSeek` | — |
| `FORMA_CANÔNICA` | Lema de referência para derivados | `Code in JavaScript1`, `Copiar do Lema` | — |
| `CLASSE_GRAMATICAL`, `SUBCLASSE`, `GÊNERO`, `NÚMERO` | Metadados gramaticais no payload | `Montar Payload DeepSeek` | — |
| `CATEGORIA_ONTOLOGICA`, `REGISTRO`, `ACEPÇÃO`, `TIPO_SENTIDO` | Contexto semântico e critérios de triagem | `Guilhotina`, `Montar Payload DeepSeek`, `Code in JavaScript` | — |
| `DEFINIÇÃO`, `EXEMPLO_DE_USO` | Contexto de sentido e exemplo no payload | `Montar Payload DeepSeek` | — |
| `ID_IMAGEM` | Identificador da imagem | `Montar Mapa de Lemas` | `Salvar Cópia` (quando há lema no mapa) |
| `NOME_ARQUIVO` | Nome do arquivo da imagem | `Montar Mapa de Lemas` | `Salvar Cópia` (quando há lema no mapa) |
| `PROMPT_FINAL` | Prompt final gerado ou motivo em `REVISAR_PROMPT` | `Montar Mapa de Lemas` | `Salvar Prompt Pronto`, `Salvar Cópia` |
| `STATUS` | Estado da palavra no pipeline | `Montar Mapa de Lemas`, `Code in JavaScript1`, `Guilhotina` | `Salvar Prompt Pronto`, `Salvar Cópia`, `Descartar Lixo` |

<a id="maquina-de-estados"></a>
### 3.2 Máquina de estados da coluna `STATUS`

| Estado | Significado no fluxo | Elegível na fila? |
|---|---|---|
| `PENDENTE` | Aguardando triagem/processamento | ✅ |
| `AGUARDANDO_PROMPT` | Elegível para montagem de prompt | ✅ |
| `AGUARDANDO_LEMA` | Derivada aguardando lema no mapa (`GERADO` com `ID_IMAGEM` e arte/prompt) | ⚠️ Só se `FORMA_CANÔNICA` estiver em `mapaLemas` |
| `PRONTO_PARA_GERAR` | Prompt v2 válido gerado; pronto para o Workflow B | ❌ |
| `REVISAR_PROMPT` | Resposta da DeepSeek ilegível ou reprovada por `g_validarObjeto` | ❌ |
| `GERADO` | Concluído / reutilizado do lema | ❌ |
| `NAO_APLICAVEL` | Fora do escopo visual ou `null` explícito da DeepSeek | ❌ |

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="no-a-no"></a>
## 🔬 4. Documentação Nó a Nó

<a id="etapa-1"></a>
### 🧱 Etapa 1 — Ingestão de Memória e Fila (Pré-Loop)

<a id="no-01"></a>
#### Nó 01 · `When clicking 'Execute workflow'` — *Manual Trigger*
Inicia a execução manualmente, evitando disparos automáticos não supervisionados.

<a id="no-02"></a>
#### Nó 02 · `Buscar Lemas Já Gerados` — *Google Sheets*
Lê os registros da aba `Sheet1` da planilha `AVBO_Matriz_Pronta_N8N` para alimentar a montagem do mapa de lemas.

<!-- IMG-PENDENTE:BEGIN (imagens ausentes: docs/images/workflow-a/02_wfa_no01-buscar-lemas_p1.png)
<details>
<summary>📸 Ver configuração no n8n — Buscar Lemas Já Gerados</summary>

![Nó 02 — Buscar Lemas Já Gerados (captura 1 de 2)](docs/images/workflow-a/02_wfa_no01-buscar-lemas_p1.png)

![Nó 02 — Buscar Lemas Já Gerados (captura 2 de 2)](docs/images/workflow-a/02_wfa_no01-buscar-lemas-gerados_p2.png)

</details>
IMG-PENDENTE:END -->

<a id="no-03"></a>
#### Nó 03 · `Montar Mapa de Lemas` — *Code (JavaScript)*
Monta o dicionário `mapa` em memória com os lemas em `STATUS === 'GERADO'` que contenham `ID_IMAGEM` e `NOME_ARQUIVO` ou `PROMPT_FINAL`.

```javascript
const mapa = {};
for (const item of $input.all()) {
  const st = String(item.json.STATUS || '').trim().toUpperCase();
  const id = String(item.json.ID_IMAGEM || '').trim();
  const arq = String(item.json.NOME_ARQUIVO || '').trim();
  const prm = String(item.json.PROMPT_FINAL || '').trim();
  if (st === 'GERADO' && id && (arq || prm)) {
    mapa[String(item.json.PALAVRA || '').trim()] = {
      ID_IMAGEM: id,
      NOME_ARQUIVO: arq,
      PROMPT_FINAL: prm,
    };
  }
}
return [{ json: { mapa } }];
```

<details>
<summary>📸 Ver configuração no n8n — Montar Mapa de Lemas</summary>

![Nó 03 — Montar Mapa de Lemas (captura 1 de 2)](docs/images/workflow-a/03_wfa_no02-montar-mapa-lemas_p1.png)

![Nó 03 — Montar Mapa de Lemas (captura 2 de 2)](docs/images/workflow-a/03_wfa_no02-montar-mapa-lemas_p2.jpg)

</details>

<a id="no-04"></a>
#### Nó 04 · `Buscar Fila Pendente` — *Google Sheets*
Lê `Sheet1` de `AVBO_Matriz_Pronta_N8N` para que o filtro seguinte avalie a fila.

<!-- IMG-PENDENTE:BEGIN (imagens ausentes: docs/images/workflow-a/04_wfa_no03-buscar-fila-pendente_p1.png, docs/images/workflow-a/04_wfa_no03-buscar-fila-pendente_p2.png)
<details>
<summary>📸 Ver configuração no n8n — Buscar Fila Pendente</summary>

![Nó 04 — Buscar Fila Pendente (captura 1 de 2)](docs/images/workflow-a/04_wfa_no03-buscar-fila-pendente_p1.png)

![Nó 04 — Buscar Fila Pendente (captura 2 de 2)](docs/images/workflow-a/04_wfa_no03-buscar-fila-pendente_p2.png)

</details>
IMG-PENDENTE:END -->

<a id="no-05"></a>
#### Nó 05 · `Code in JavaScript1` — *Code (JavaScript)*
Filtra `PENDENTE`, `AGUARDANDO_PROMPT` e `AGUARDANDO_LEMA` (com `FORMA_CANÔNICA` presente em `mapaLemas`), exigindo `row_number >= 2` e limitando o lote a `MAX_PROMPTS_POR_EXECUCAO = 400`.

```javascript
const MAX_PROMPTS_POR_EXECUCAO = 400; // processa todas as ~317 palavras de uma vez
const mapaLemas = $('Montar Mapa de Lemas').first().json.mapa || {};
const saida = [];

for (const item of $input.all()) {
  const s = String(item.json.STATUS || '').trim().toUpperCase();
  const rn = Number(item.json.row_number);
  if (!Number.isInteger(rn) || rn < 2) continue;

  if (s === 'AGUARDANDO_PROMPT' || s === 'PENDENTE') {
    saida.push(item);
  } else if (s === 'AGUARDANDO_LEMA') {
    const fc = String(item.json.FORMA_CANÔNICA || '').trim();
    if (fc && Boolean(mapaLemas[fc])) {
      saida.push(item);
    }
  }
  if (saida.length >= MAX_PROMPTS_POR_EXECUCAO) break;
}
return saida;
```

<details>
<summary>📸 Ver configuração no n8n — Code in JavaScript1 (Filtro de Fila)</summary>

![Nó 05 — Filtro de Fila JS (captura 1 de 2)](docs/images/workflow-a/05_wfa_no04-filtro-fila-js_p1.jpg)

![Nó 05 — Filtro de Fila JS (captura 2 de 2)](docs/images/workflow-a/05_wfa_no04-filtro-fila-js_p2.jpg)

</details>

<a id="etapa-2"></a>
### 🔁 Etapa 2 — Controle de Iteração e Roteamento Ontológico

<a id="no-06"></a>
#### Nó 06 · `Loop Over Items` — *Split In Batches*
Itera sobre os itens filtrados e envia cada item para o roteamento da `Guilhotina`.

<a id="no-07"></a>
#### Nó 07 · `Guilhotina` — *Switch*
Encaminha cada item para uma das três saídas:
- **Derivado:** `STATUS` normalizado igual a `AGUARDANDO_LEMA` → `Copiar do Lema`.
- **Aprovado:** `CATEGORIA_ONTOLOGICA` em `["Objeto","Animal","Alimento","Material/Substância","Vestuário","Transporte","Vegetal"]`, `TIPO_SENTIDO !== 'Conotativo'`, `REGISTRO !== 'Gíria'` e `REGISTRO !== 'Chulo'` → `Montar Payload DeepSeek`.
- **Fallback (`extra`):** demais casos → `Descartar Lixo`.

<details>
<summary>📸 Ver configuração no n8n — Guilhotina</summary>

![Nó 07 — Guilhotina regra derivado](docs/images/workflow-a/06_wfa_no05-guilhotina-regra-derivado_p1.png)

![Nó 07 — Guilhotina regra aprovado](docs/images/workflow-a/06_wfa_no05-guilhotina-regra-aprovado_p2.png)

![Nó 07 — Guilhotina fallback](docs/images/workflow-a/06_wfa_no05-guilhotina-fallback_p3.png)

</details>

<a id="etapa-3a"></a>
### ✍️ Etapa 3A — Ramo Aprovado (Engenharia de Prompt via DeepSeek)

<a id="no-08"></a>
#### Nó 08 · `Montar Payload DeepSeek` — *Edit Fields (Set)*
Monta o campo `PROMPT_BLINDADO` com os dados lexicais, contexto semântico e definição/exemplo da palavra, preservando os demais campos (`includeOtherFields: true`).

<details>
<summary>📸 Ver configuração no n8n — Montar Payload DeepSeek</summary>

![Nó 08 — Montar Payload DeepSeek (captura 1 de 2)](docs/images/workflow-a/07_wfa_no06-montar-payload-deepseek_p1.png)

![Nó 08 — Montar Payload DeepSeek (captura 2 de 2)](docs/images/workflow-a/07_wfa_no06-montar-payload-deepseek_p2.png)

</details>

<a id="no-09"></a>
#### Nó 09 · `API DeepSeek` — *HTTP Request*
Envia requisição `POST` para `https://api.deepseek.com/chat/completions` (`deepseek-chat`, `temperature: 0.2`, `response_format: { "type": "json_object" }`, `timeout: 45000`, `maxTries: 3`, `waitBetweenTries: 3000`).

<details>
<summary>📸 Ver configuração no n8n — API DeepSeek</summary>

![Nó 09 — API DeepSeek auth](docs/images/workflow-a/08_wfa_no07-api-deepseek-auth_p1.png)

![Nó 09 — API DeepSeek body](docs/images/workflow-a/08_wfa_no07-api-deepseek-body_p2.png)

![Nó 09 — API DeepSeek payload](docs/images/workflow-a/08_wfa_no07-api-deepseek-payload_p3.png)

</details>

<a id="no-10"></a>
#### Nó 10 · `Code in JavaScript` — *Code (JavaScript)*
Interpreta o JSON retornado pela DeepSeek com proteção `try/catch`, aplica a guarda anti-contaminação `g_validarObjeto` (com exceções documentadas por `ID_IMAGEM` em `G_EXC_POR_ID`) e define:
- `PRONTO_PARA_GERAR` com `PROMPT_FINAL` no Template v2 quando válido;
- `NAO_APLICAVEL` quando o retorno for explicitamente `null` / `'null'` / `'n/a'`;
- `REVISAR_PROMPT` quando a resposta for ilegível ou violar as regras de validação.

<details>
<summary>📸 Ver configuração no n8n — Code in JavaScript (Parser e Validador)</summary>

![Nó 10 — Parser DeepSeek JS (captura 1 de 2)](docs/images/workflow-a/09_wfa_no08-parser-deepseek-js_p1.png)

![Nó 10 — Parser DeepSeek JS (captura 2 de 2)](docs/images/workflow-a/09_wfa_no08-parser-deepseek-js_p2.png)

</details>

<a id="no-11"></a>
#### Nó 11 · `Salvar Prompt Pronto` — *Google Sheets*
Atualiza a linha correspondente por `row_number` gravando `STATUS` e `PROMPT_FINAL`.

<a id="etapa-3b"></a>
### ♻️ Etapa 3B — Ramo Derivado (Reuso de Lemas)

<a id="no-12"></a>
#### Nó 12 · `Copiar do Lema` — *Code (JavaScript)*
Busca em `mapa` a entrada correspondente a `item.json.FORMA_CANÔNICA`; se encontrada, copia `ID_IMAGEM`, `NOME_ARQUIVO` e `PROMPT_FINAL` e define `STATUS = 'GERADO'`; caso contrário, define `STATUS = 'AGUARDANDO_LEMA'`.

```javascript
const mapa = $('Montar Mapa de Lemas').first().json.mapa;

return $input.all().map(item => {
  const canonica = mapa[item.json.FORMA_CANÔNICA];

  if (canonica) {
    item.json.ID_IMAGEM = canonica.ID_IMAGEM;
    item.json.NOME_ARQUIVO = canonica.NOME_ARQUIVO;
    item.json.PROMPT_FINAL = canonica.PROMPT_FINAL;
    item.json.STATUS = 'GERADO';
  } else {
    item.json.STATUS = 'AGUARDANDO_LEMA';
  }
  return item;
});
```

<a id="no-13"></a>
#### Nó 13 · `Salvar Cópia` — *Google Sheets*
Atualiza a linha por `row_number` com `ID_IMAGEM`, `NOME_ARQUIVO`, `PROMPT_FINAL` e `STATUS`.

<details>
<summary>📸 Ver configuração no n8n — Salvar Cópia</summary>

![Nó 13 — Salvar Cópia (captura 1 de 3)](docs/images/workflow-a/12_wfa_no11-salvar-copia_p1.png)

![Nó 13 — Salvar Cópia (captura 2 de 3)](docs/images/workflow-a/12_wfa_no11-salvar-copia_p2.png)

![Nó 13 — Salvar Cópia (captura 3 de 3)](docs/images/workflow-a/12_wfa_no11-salvar-copia_p3.png)

</details>

<a id="etapa-3c"></a>
### 🗑️ Etapa 3C — Ramo Fallback (Descarte Controlado)

<a id="no-14"></a>
#### Nó 14 · `Descartar Lixo` — *Google Sheets*
Atualiza a linha por `row_number` definindo `STATUS = "NAO_APLICAVEL"`.

<a id="etapa-4"></a>
### ⏱️ Etapa 4 — Convergência e Controle de Taxa

<a id="no-15"></a>
#### Nó 15 · `Wait` — *Wait*
Aguarda `2` unidades (`amount: 2`) após cada item gravado antes de retornar ao `Loop Over Items`.

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="blindagem"></a>
## 🛡️ 5. Arquitetura de Blindagem, Boas Práticas e Segurança

- **Sanitização de workflow para repositório público:** o arquivo `workflows/avbo-workflow-a-deepseek-blindado-v2-github.json` utiliza placeholders (`GOOGLE_SHEET_ID_PLACEHOLDER`, `CREDENTIAL_ID_PLACEHOLDER`, `INSTANCE_ID_PLACEHOLDER`, `WORKFLOW_ID_PLACEHOLDER`) e não contém credenciais ou IDs reais de produção[cite: 5].
- **Validação determinística antes da geração de imagem:** a função `g_validarObjeto` verifica formato, abertura, vista final, ausência de termos de corpo/pessoa/cenário/relação espacial/negação/ação/texto indesejado (respeitando exceções documentadas em `G_EXC_POR_ID`)[cite: 5].
- **Isolamento de falhas:** falhas de parse ou validação não derrubam o lote nem viram `NAO_APLICAVEL` indevidamente — são registradas como `REVISAR_PROMPT`[cite: 5].

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="como-replicar"></a>
## 🚀 6. Como Replicar / Pré-requisitos

1. Instância do **n8n** com conectividade à API do Google Sheets e à API da DeepSeek (`https://api.deepseek.com/chat/completions`).
2. Planilha **`AVBO_Matriz_Pronta_N8N`** com a aba **`Sheet1`** e as colunas descritas na Seção 3.
3. Credenciais configuradas no cofre do n8n (`googleSheetsOAuth2Api` e `httpMultipleHeadersAuth`).
4. Importação do arquivo `workflows/avbo-workflow-a-deepseek-blindado-v2-github.json` e vinculação das credenciais locais antes da execução.

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="roadmap"></a>
## 🗺️ 7. Roadmap — Próxima Etapa

- Consolidar a documentação e os artefatos do **Workflow B** em `automation/avbo-workflow-b/`.
- Estruturar a documentação do **Workflow C** em `automation/avbo-workflow-c/`.
- Manter os scripts utilitários de validação e checagem de `README` em `automation/scripts/`.

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="referencias"></a>
## 📚 8. Referências Técnicas e Documentação Oficial

### n8n — Plataforma, Nós e Expressões
- **Visão geral do n8n:** [n8n Documentation](https://docs.n8n.io/)
- **Expressões e variáveis (`$json`, `$input`, acesso a nós anteriores):** [n8n Expressions](https://docs.n8n.io/code/expressions/)
- **Nó `Code` (JavaScript em `Run Once for All Items`):** [n8n Code Node](https://docs.n8n.io/code/code-node/)
- **Nó `Split In Batches` (`Loop Over Items` e controle de lotes):** [n8n Split In Batches Node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.splitinbatches/)
- **Nó `Switch` (roteamento por regras e saída de fallback):** [n8n Switch Node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.switch/)
- **Nó `Edit Fields` (`Set` e manipulação de campos):** [n8n Edit Fields (Set) Node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.set/)
- **Nó `HTTP Request` (chamadas REST, `timeout`, `retryOnFail` e credenciais):** [n8n HTTP Request Node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.httprequest/)
- **Nó `Wait` (pausas e controle de ritmo no fluxo):** [n8n Wait Node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.wait/)
- **Nó `Google Sheets` (leitura e atualização por coluna de correspondência):** [n8n Google Sheets Node](https://docs.n8n.io/integrations/builtin/core-nodes/n8n-nodes-base.googlesheets/)

### APIs, Quotas e Linguagem
- **DeepSeek API — Chat Completions, `deepseek-chat`, `response_format` e códigos de erro:** [DeepSeek API Docs](https://api-docs.deepseek.com/)
- **Google Sheets API — Visão geral e limites de requisição/quotas:** [Google Sheets API Limits & Quotas](https://developers.google.com/workspace/sheets/api/limits)
- **JavaScript (ES6+) — `JSON.parse`, `String.prototype.trim()`, arrays e objetos:** [MDN Web Docs — JavaScript](https://developer.mozilla.org/pt-BR/docs/Web/JavaScript)

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>

---

<a id="licenca"></a>
## 📄 9. Contribuindo e Licença

Este componente está licenciado sob a licença **MIT** — consulte o arquivo [`LICENSE`](LICENSE) para mais detalhes.

<p align="right"><a href="#readme-top">↑ voltar ao topo</a></p>