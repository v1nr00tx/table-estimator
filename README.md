# 📊 Estimador de Tamanho de Tabelas Oracle

Uma ferramenta web simples, executada via Docker, para estimar o tamanho de uma tabela Oracle com base no seu DDL (`CREATE TABLE`), parâmetros de crescimento e retenção.

## 🚀 O que a ferramenta faz?

Este projeto fornece uma interface web local onde você pode:

* **Colar um DDL** de `CREATE TABLE` do Oracle.
* **Fazer upload de um arquivo `.sql`** contendo o DDL.
* **Definir parâmetros** como inserts diários, dias de retenção, fator de índice e compressão.
* **Receber um relatório** detalhado que estima:
    * O tamanho médio de uma única linha.
    * Uma projeção de crescimento de dados (Diário, Mensal, Anual).
    * O tamanho total esperado com base no seu período de retenção.

## 🛠️ Tecnologias Utilizadas

* **Backend:** Python 3.11
* **Servidor Web:** Flask
* **Cálculos/Relatórios:** Pandas
* **Frontend:** HTML5 e CSS
* **Ambiente:** Docker

---

## ⚙️ Como Configurar e Executar Localmente

Você não precisa "clonar" um repositório, pois os arquivos estão com você. Siga estes passos para organizar os arquivos e subir o contêiner.

### 1. Estrutura de Pastas

Para que o Flask e o Docker funcionem corretamente, seus arquivos **devem** estar organizados nesta estrutura:
```
seu-projeto/ 
├── static/ 
│ └── style.css 
├── templates/ 
│ ├── index.html 
│ └── result.html 
├── app.py 
├── estimator.py 
├── Dockerfile 
├── requirements.txt 
└── README.md (Este arquivo)
```

**Por quê?**

* O Flask, por padrão, procura arquivos HTML na pasta `templates`.
* O Flask, por padrão, serve arquivos estáticos (CSS, JS, Imagens) da pasta `static`.
* O `Dockerfile` copia tudo (`COPY . .`) para dentro da imagem, mantendo essa estrutura.

### 2. Conteúdo dos Arquivos

Certifique-se de que o conteúdo de cada arquivo (que forneci nas respostas anteriores) esteja salvo no local correto da estrutura acima.

* `app.py`: O servidor Flask (com as rotas `/` e `/analisar`).
* `estimator.py`: A lógica de cálculo (parsing do DDL, estimativas).
* `requirements.txt`: Contém apenas `Flask` e `pandas`.
* `Dockerfile`: Define a imagem do contêiner.
* `static/style.css`: O CSS para estilização.
* `templates/index.html`: A página inicial com o formulário.
* `templates/result.html`: A página que exibe os resultados.

### 3. Construa a Imagem Docker

Abra seu terminal na pasta raiz do projeto (`seu-projeto/`) e execute o comando `build`:

```bash
docker build -t oracle-estimator .
docker build: Inicia o processo de construção.
```
-t oracle-estimator: Dá um "tag" (nome) à sua imagem.

.: Indica que o Dockerfile está na pasta atual.

4. Execute o Contêiner
Após o build ser concluído, inicie seu contêiner:

```

docker run --d --name oracle-estimator -p 5000:5000 oracle-estimator
docker run: Executa um contêiner a partir de uma imagem.
```
--rm: (Opcional, mas recomendado) Remove o contêiner automaticamente quando ele é parado.

--name oracle-estimator: Dá um nome fixo ao contêiner (útil para docker stop).

-p 5000:5000: Mapeia a porta 5000 da sua máquina para a porta 5000 do contêiner.

oracle-estimator: O nome da imagem que você quer usar (a que você acabou de construir).

5. Acesse a Ferramenta
Abra seu navegador e acesse: http://localhost:5000

ℹ️ Legenda dos Parâmetros (Explicação Detalhada)
Para obter uma estimativa precisa, é crucial entender cada campo do formulário.

🧱 DDL da Tabela (Texto ou Arquivo)
A ferramenta precisa da definição de colunas da sua tabela.

O que faz: Ela lê o bloco CREATE TABLE ... (...) e extrai os nomes e tipos de cada coluna.

Tecnologia Aceita: DDL do Oracle SQL.

Limitações:

Ignora constraints, partitions, TABLESPACE, etc. O foco é apenas nas colunas.

Processa apenas o primeiro CREATE TABLE encontrado.

VARCHAR2(n): Assume um uso médio de 50% do tamanho (ex: VARCHAR2(100) é estimado em 50 bytes).

CHAR(n): Assume uso de 100% (como o Oracle faz).

NUMBER(p): Usa a fórmula oficial do Oracle para estimar o tamanho com base na precisão.

CLOB/BLOB: Impossível saber o tamanho real. A ferramenta usa uma estimativa fixa de 10KB (10240 bytes) por LOB.

📈 Inserts por dia
A quantidade média de novos registros que entram na tabela diariamente. Este é o multiplicador base para todo o cálculo de crescimento.

📅 Retenção (dias)
O tempo, em dias, que os dados permanecem na tabela antes de serem expurgados (deletados ou arquivados).

Exemplo: Se você insere 1.000 linhas por dia e retém por 90 dias, sua tabela se estabilizará em torno de 90.000 linhas.

Use 0 se não houver expurgo: Se os dados nunca são deletados, o relatório mostrará uma projeção de crescimento contínuo (por padrão, em 5 anos).

⚙️ Fator de índice
Representa todo o espaço "extra" que não é ocupado pelos dados brutos. Isso inclui índices (PKs, FKs, índices customizados), metadados de bloco, PCTFREE, etc.

1.0: Tabela "heap" pura, sem nenhum índice (muito raro).

1.2: (Padrão) Uma boa estimativa para tabelas com Chave Primária e 1 ou 2 índices leves.

1.5 – 2.0: Use valores maiores para tabelas com muitos índices, índices complexos (bitmap, function-based) ou muitas constraints.

🗜️ Compressão
Um multiplicador que representa a eficiência da compressão (como OLTP ou HCC). Não é a porcentagem de redução.

1.0: (Padrão) Sem compressão. O tamanho será 100% do original.

0.7: Compressão leve (ex: OLTP). O tamanho final será 70% do original (ou seja, uma redução de 30%).

0.3 – 0.5: Compressão alta. O tamanho final será entre 30% e 50% do original.

⚠️ Possíveis Erros e Soluções
Erro (no terminal): docker: Error response from daemon: Conflict. The container name "/oracle-estimator" is already in use...

Causa: Você tentou rodar o docker run --name ... mas um contêiner com esse nome já existe (provavelmente de uma execução anterior que não foi removida).

Solução: Remova o contêiner antigo e tente novamente:

```
docker rm oracle-estimator
```
Erro (no navegador): ValueError: Não foi possível encontrar um bloco CREATE TABLE válido no DDL.

Causa: O texto DDL que você colou ou o arquivo que você enviou não contém a string CREATE TABLE ... (.

Solução: Verifique seu DDL e tente novamente.

Erro (no navegador): Erro: Envie *apenas* o texto DDL ou o arquivo .sql, não ambos.

Causa: Você colou um texto na área textarea e selecionou um arquivo no input file.

Solução: Limpe um dos campos. Use apenas um por vez.

Erro (no navegador): Erro: Você deve colar o DDL ou enviar um arquivo .sql.

Causa: Você clicou em "Gerar Estimativa" sem fornecer um DDL (nem texto, nem arquivo).

Solução: Forneça o DDL.