# VizGov

Plataforma de visualização de dados fiscais públicos do Brasil. Apresenta receitas e despesas do governo federal e dos 26 estados e do Distrito Federal, com série histórica desde 2015, a partir de dados oficiais do Tesouro Nacional.

[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Flask](https://img.shields.io/badge/Flask-3.1-000000?logo=flask)](https://flask.palletsprojects.com/)
[![pandas](https://img.shields.io/badge/pandas-3.1-150458?logo=pandas)](https://pandas.pydata.org/)
[![Chart.js](https://img.shields.io/badge/Chart.js-4.4-FF6384?logo=chartdotjs&logoColor=white)](https://www.chartjs.org/)
[![D3.js](https://img.shields.io/badge/D3.js-7.8-F9A03C?logo=d3dotjs&logoColor=white)](https://d3js.org/)
[![Licença](https://img.shields.io/badge/licen%C3%A7a-MIT-lightgrey)](LICENSE)

![Página inicial do VizGov com mapa coroplético dos estados](docs/inicio.jpg)

## Sumário

- [Visão geral](#visão-geral)
- [Funcionalidades](#funcionalidades)
- [Fonte de dados e metodologia](#fonte-de-dados-e-metodologia)
- [Arquitetura](#arquitetura)
- [Instalação](#instalação)
- [Coleta de dados](#coleta-de-dados)
- [API](#api)
- [Testes](#testes)
- [Limitações](#limitações)
- [Histórico do projeto](#histórico-do-projeto)
- [Licença](#licença)
- [Autor](#autor)

## Visão geral

Os dados fiscais dos entes federativos são públicos, mas estão distribuídos em relatórios extensos e em formatos pouco acessíveis ao cidadão. O VizGov coleta esses dados de forma automatizada, padroniza a estrutura e os apresenta em painéis interativos, permitindo comparar estados entre si e com a União ao longo do tempo.

| Painel de Receitas | Painel de Despesas |
|---|---|
| ![Painel de Receitas](docs/receitas.jpg) | ![Painel de Despesas](docs/despesas.jpg) |

## Funcionalidades

- **Mapa coroplético:** distribuição de receitas ou despesas por estado, construída com D3.js e TopoJSON.
- **Painel de Receitas:** composição da arrecadação por origem, total do ano e comparação com a União.
- **Painel de Despesas:** execução orçamentária (valores liquidados) por função de governo.
- **Série histórica:** evolução anual desde 2015 para o estado selecionado e para a União.
- **Seletor de estado:** busca por sigla ou nome, com atualização dos painéis sem recarregar a página.
- **Atualização automática:** ao iniciar, o servidor coleta os dados ausentes e atualiza os do ano corrente e do anterior, que ainda recebem novas publicações.

## Fonte de dados e metodologia

Todos os dados vêm da API REST do **SICONFI** (Sistema de Informações Contábeis e Fiscais do Setor Público Brasileiro), mantida pela Secretaria do Tesouro Nacional. O VizGov não produz nem altera os valores: apenas coleta, filtra e agrega.

| Demonstrativo | Conteúdo | Valor utilizado |
|---|---|---|
| RREO, Anexo 03 | Receitas correntes por origem | Soma das colunas mensais do exercício (`<MR-N>` a `<MR>`) |
| RREO, Anexo 02 | Despesas por função de governo | `DESPESAS LIQUIDADAS ATÉ O BIMESTRE (d)`, exceto intraorçamentárias |

**Período de referência.** Para anos encerrados, utiliza-se o relatório do 6º bimestre, que contém o exercício completo. Para o ano corrente, utiliza-se o bimestre mais recente publicado.

**Receitas acumuladas no ano.** A coluna `TOTAL (ÚLTIMOS 12 MESES)` do Anexo 03 representa uma janela móvel de doze meses, e não o acumulado do exercício. Por esse motivo, o VizGov soma apenas as colunas mensais correspondentes aos meses já decorridos do ano. No 6º bimestre o resultado coincide com a coluna total.

**Despesas.** São consideradas apenas as 28 funções de governo definidas pela Portaria MOG nº 42/1999, descartando subfunções e linhas de totalização.

## Arquitetura

```
API SICONFI  ->  extract.py (coleta e tratamento com pandas)  ->  database/{UF}/{tipo}_{ano}.json
                                                                          |
                                                          main.py (Flask: páginas e API JSON)
                                                                          |
                                                    Navegador (Bootstrap 5, Chart.js, D3.js)
```

```
vizgov/
├── database/              Dados coletados, um diretório por ente (BR, AC, AL, ...)
├── docs/                  Imagens utilizadas neste README
├── templates/
│   ├── base.html          Layout comum (navegação e rodapé)
│   ├── index.html         Página inicial com o mapa coroplético
│   ├── painel.html        Painel de Receitas e de Despesas
│   └── about.html         Página "Sobre"
├── extract.py             Coleta (ETL) e interface de linha de comando
├── main.py                Aplicação Flask
├── test_extract.py        Testes automatizados
├── requirements.txt       Dependências da aplicação
└── requirements-dev.txt   Dependências de desenvolvimento
```

Formato dos arquivos de dados:

```jsonc
// database/SC/receitas_2025.json
[
  {"ORIGEM RECEITA": "Impostos, Taxas e Contribuições de Melhoria", "VALOR REALIZADO": 56474443981.92},
  {"ORIGEM RECEITA": "Transferências Correntes", "VALOR REALIZADO": 12483111595.60}
]

// database/SC/despesas_2025.json
[
  {"funcao": "Previdência Social", "valor": 11053631468.44},
  {"funcao": "Educação", "valor": 8635556586.83}
]
```

## Instalação

Pré-requisito: Python 3.10 ou superior.

```bash
git clone https://github.com/jpebecker/VizGov.git
cd VizGov

python -m venv venv
source venv/bin/activate        # Linux/macOS
venv\Scripts\activate           # Windows

pip install -r requirements.txt
python main.py
```

A aplicação fica disponível em `http://localhost:5000`. O repositório já inclui a base de dados coletada; ao iniciar, o servidor atualiza em segundo plano apenas o que estiver ausente ou desatualizado.

Para habilitar o modo de depuração do Flask em desenvolvimento, defina `FLASK_DEBUG=1` antes de executar. Não utilize esse modo em ambientes públicos.

## Coleta de dados

O `extract.py` também funciona como ferramenta de linha de comando para coleta e recoleta.

| Comando | Efeito |
|---|---|
| `python extract.py` | Coleta o ano corrente para todos os entes |
| `python extract.py --anos 2023 2024` | Coleta anos específicos |
| `python extract.py --ufs BR SC SP` | Coleta apenas os entes informados |
| `python extract.py --all --start 2015` | Coleta toda a série a partir de 2015 |
| `python extract.py --ufs BR --anos 2024 --force` | Força a recoleta, mesmo com arquivo atualizado |
| `python extract.py --list-ufs` | Lista os entes disponíveis e seus códigos IBGE |

Arquivos existentes são preservados, exceto os do ano corrente e do anterior com mais de sete dias, que são atualizados. A coleta completa de um ano para os 28 entes leva cerca de três minutos, devido ao intervalo entre requisições adotado para não sobrecarregar a API pública.

## API

Todas as rotas aceitam apenas `GET`. O parâmetro `tipo` assume `receitas` ou `despesas`.

| Rota | Retorno |
|---|---|
| `/` | Página inicial com o mapa |
| `/receitas?uf=SC&ano=2025` | Painel de Receitas |
| `/despesas?uf=SC&ano=2025` | Painel de Despesas |
| `/sobre` | Página sobre o projeto |
| `/api/{tipo}?uf=SC&ano=2025` | Dados do painel em JSON |
| `/api/historico/{tipo}?uf=SC` | Série anual do estado e da União |
| `/api/mapa/{tipo}?ano=2025` | Total por estado para o mapa |
| `/api/anos/{tipo}` | Anos disponíveis na base local |

Parâmetros inválidos são substituídos pelos valores padrão (`uf=BR` e o ano corrente).

## Testes

```bash
pip install -r requirements-dev.txt
python -m pytest
```

Os testes cobrem as regras de seleção de bimestre e de colunas mensais, a agregação dos gráficos, a política de atualização dos arquivos e o formato das respostas da API.

## Limitações

- **Defasagem bimestral.** O SICONFI publica dados consolidados por bimestre, e o bimestre vigente costuma estar em fase de envio pelos entes. Os valores do ano corrente refletem, portanto, a execução de aproximadamente dois meses atrás.
- **Padronização em vez de atualidade.** Os portais de transparência estaduais oferecem dados mais recentes, mas cada um possui estrutura própria. O SICONFI foi escolhido por oferecer um formato único para todos os entes.
- **Escopo.** São apresentadas apenas receitas correntes e despesas por função. Receitas de capital, municípios e subfunções não fazem parte do escopo atual.

## Histórico do projeto

O VizGov foi desenvolvido inicialmente como trabalho final da disciplina CIN7405 (Projeto de Informatização) da Universidade Federal de Santa Catarina (UFSC), com dados de Santa Catarina e da União obtidos do Portal da Transparência. Após a entrega acadêmica, o projeto foi reestruturado: a fonte passou a ser a API do SICONFI, a cobertura foi ampliada para todos os estados e a interface ganhou o mapa coroplético e a série histórica.

## Licença

Distribuído sob a licença MIT. Consulte o arquivo [LICENSE](LICENSE).

## Autor

**João Pedro Becker Schneider**, Ciência da Informação, UFSC

[GitHub](https://github.com/jpebecker) · [LinkedIn](https://linkedin.com/in/jpebecker)
