# Pipeline de dados: alunos com TEA nas escolas do Ceará

![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Pandas](https://img.shields.io/badge/Pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)
![NumPy](https://img.shields.io/badge/NumPy-013243?style=for-the-badge&logo=numpy&logoColor=white)
![Requests](https://img.shields.io/badge/Requests-2.31%2B-FFD43B?style=for-the-badge&logo=python&logoColor=black)
![SQLite](https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white)
![Git](https://img.shields.io/badge/Git-F05032?style=for-the-badge&logo=git&logoColor=white)
![GitHub](https://img.shields.io/badge/GitHub-181717?style=for-the-badge&logo=github&logoColor=white)

Projeto da disciplina de Linguagens de Programação, Pós-graduação em Engenharia de Dados (UNIFOR).
Professor: Ms. Alex Lima.

Pipeline em Python (extração → transformação → carga) que cruza duas bases do INEP para analisar a
**escolarização de alunos com Transtorno do Espectro Autista (TEA)** nos municípios do Ceará:
quantos estão matriculados, quantos estudam em classe comum (inclusão), como esse número cresce
ano a ano e qual é a estrutura das escolas (sala de AEE e acessibilidade).

## Fontes de dados

| # | Fonte | Formato | O que traz |
|---|---|---|---|
| 1 | [Microdados do Censo Escolar (INEP)](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar) | ZIP com CSV (`;`, latin-1) | Uma linha por escola: matrículas, educação especial, sala de AEE, acessibilidade |
| 2 | [Sinopse Estatística da Educação Básica (INEP)](https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/sinopses-estatisticas/educacao-basica) | ZIP com XLSX | Matrículas da educação especial **por tipo, com TEA separado**, por município (tabelas 1.44 e 1.50) |

Anos padrão: 2022, 2023 e 2024. A extração gera mais de 10 mil registros no total (escolas + linhas
da sinopse), acima do mínimo exigido.

> **Limitações:** os microdados públicos não identificam o aluno, então a informação de TEA vem da
> Sinopse, agregada por município. A Sinopse não cruza TEA com idade, por isso os números incluem
> todas as etapas da educação básica (a maior parte dos alunos com TEA está no ensino fundamental).

## Estrutura

```
pipeline/
├── src/
│   ├── main.py              # executável principal
│   ├── config.py            # caminhos, anos, UF, URLs e colunas
│   ├── exceptions.py        # exceções próprias (PipelineError, ExtracaoError...)
│   ├── task.py              # classe base abstrata Task
│   ├── pipeline.py          # classe Pipeline (orquestra as tarefas)
│   ├── tasks/
│   │   ├── __init__.py      # interface pública do pacote (__all__, __version__)
│   │   ├── fontes.py        # classes de fonte: MicrodadosCensoEscolar, SinopseEstatistica
│   │   ├── extrair.py       # tarefa Extrair (percorre as fontes)
│   │   ├── transformar.py   # limpeza, padronização e indicadores
│   │   └── carregar.py      # junção das fontes, indicadores finais → CSV + SQLite
│   └── utils/
│       ├── __init__.py      # interface pública do pacote (__all__)
│       ├── logger.py        # logger + decorators (registrar_execucao, retry)
│       └── download.py      # download com retry e mensagens de erro
├── data/
│   ├── raw/                 # ZIPs do INEP (não versionados)
│   ├── input.csv            # extração: escolas do CE (microdados)
│   ├── input_tea.csv        # extração: tabelas de TEA por município (sinopse)
│   ├── stage.csv            # transformação: escolas limpas e enriquecidas
│   ├── stage_tea.csv        # transformação: TEA por município/ano padronizado
│   ├── output.csv           # carga: indicadores de TEA por município e ano
│   └── censo_escolar.db     # SQLite: escolas, tea_municipio, indicadores_tea
├── logs/
│   └── execucao.log
├── pyproject.toml           # configuração do projeto como distribuição instalável
├── requirements.txt
└── README.md
```

## Como executar

```bash
# 1. criar e ativar o ambiente virtual
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # Linux/Mac

# 2. instalar as dependências
pip install -r requirements.txt

# 3. rodar a pipeline
python src/main.py

# opcional: escolher anos e estado
python src/main.py --anos 2023 2024 --uf CE
```

**Opcional: instalar como pacote.** O `pyproject.toml` permite instalar o projeto em modo
editável e importar os pacotes `tasks` e `utils` de qualquer diretório do ambiente:

```bash
python -m pip install -e .
python -m pip show pipeline-tea-censo-escolar
```

Na primeira execução a pipeline baixa os arquivos do INEP para `data/raw/` (algumas centenas de MB,
então demora). Nas próximas execuções ela usa os arquivos locais.

**Se o download falhar** (erro de certificado SSL ou mudança de endereço no site do INEP), baixe os
arquivos pelo navegador e salve em `data/raw/` **sem descompactar**, com estes nomes:

- `microdados_censo_escolar_ANO.zip`: em gov.br/inep → Dados Abertos → Microdados → Censo Escolar
- `sinopse_estatistica_censo_escolar_ANO.zip`: em gov.br/inep → Dados Abertos → Sinopses Estatísticas → Educação Básica

### Saída esperada

```
Executando tarefa: Extrair
Tarefa Extrair finalizada com sucesso.

Executando tarefa: Transformar
Tarefa Transformar finalizada com sucesso.

Executando tarefa: Carregar
Tarefa Carregar finalizada com sucesso.
```

### Log (`logs/execucao.log`)

```
[2026-11-27 20:05:49] Extrair > sinopse 2024: aba '1.44' (classe_comum) com 184 municípios de CE
[2026-11-27 20:05:49] Extrair: OK - 8.074s
[2026-11-27 20:05:49] Transformar > TEA 2024: 184 municípios, 69,888 matrículas de TEA
[2026-11-27 20:05:49] Transformar: OK - 0.141s
[2026-11-27 20:05:49] Carregar: OK - 0.112s
```

## O que cada etapa faz

**Extrair** (`tasks/extrair.py` + `tasks/fontes.py`)
- Cada fonte é uma classe que herda de `FonteDados`. As fontes são criadas no `main.py` e
  passadas para a `ExtrairTask` pelo construtor (padrão Strategy).
- Microdados: baixa o ZIP, acha o CSV de escolas, lê em pedaços (`chunksize`) só as colunas
  necessárias e filtra a UF.
- Sinopse: baixa o ZIP, tira o XLSX, encontra as tabelas de TEA pelo título (funciona mesmo se a
  numeração da aba mudar de um ano pro outro), interpreta o cabeçalho de várias linhas e filtra os
  municípios da UF.
- Download com `@retry`, validação de colunas e conferência do mínimo de 10.000 registros.

**Transformar** (`tasks/transformar.py`)
- Escolas: converte tipos, remove escolas paralisadas, duplicadas ou sem aluno, registra
  inconsistências no log e cria indicadores por escola (ex.: recebe educação especial mas **não tem
  sala de AEE**).
- TEA: padroniza os nomes de coluna (sem acento, em maiúsculas), identifica a coluna de autismo,
  trata nulos e duplicados e transforma classe comum/exclusiva em colunas (uma linha por
  município/ano).

**Carregar** (`tasks/carregar.py`)
- Agrega as escolas por município e junta com a tabela de TEA.
- Faz uma validação cruzada: compara o total da educação especial nas duas fontes e avisa no log
  quando a diferença passa de 5%.
- Indicadores finais em `output.csv` e no SQLite:

| Indicador | Significado |
|---|---|
| `matriculas_tea` | alunos com TEA matriculados (classe comum + exclusiva) |
| `pct_tea_em_classe_comum` | % de alunos com TEA incluídos em classe comum |
| `variacao_pct_tea_ano_anterior` | crescimento das matrículas de TEA em relação ao ano anterior |
| `tea_por_100_alunos` | alunos com TEA a cada 100 matrículas do município |
| `pct_tea_na_educacao_especial` | participação do TEA no total da educação especial |
| `alunos_tea_por_escola_com_aee` | alunos com TEA por escola que tem sala de AEE |
| `pct_escolas_inclusivas_sem_aee` | % das escolas com educação especial que não têm sala de AEE |
| `pct_escolas_acessiveis` | % das escolas com algum recurso de acessibilidade |

## Conceitos aplicados

- **Orientação a objetos:** classes abstratas `Task` e `FonteDados` (com `ABC` e `@abstractmethod`),
  herança nas três tarefas e nas duas fontes, polimorfismo (cada fonte implementa o seu `extrair()`)
  e composição (a `Pipeline` guarda e executa as tarefas).
- **Tratamento de exceções:** hierarquia própria (`PipelineError` → `ExtracaoError`,
  `TransformacaoError`, `CargaError`), com `raise ... from erro` para manter a causa original e
  tratamento centralizado no `main.py`.
- **Decorators:** `@registrar_execucao` (status, tempo de execução e log de cada tarefa) e
  `@retry(tentativas, espera)` (novas tentativas de download em caso de falha de conexão).
- **Padrões de projeto:** Strategy (as fontes de dados são criadas no `main.py` e passadas para a
  `ExtrairTask`) e princípios SOLID (uma responsabilidade por classe; nova fonte = nova subclasse,
  sem alterar a tarefa).
- **Módulos e pacotes:** pacotes `tasks` e `utils`, com `__init__.py` definindo a interface pública
  (`__all__`), configurações centralizadas em `config.py` e `pyproject.toml` para instalação.
- **Logs em arquivo:** `logging` configurado no `main.py`, registrando status e tempo de cada
  execução em `logs/execucao.log`.
