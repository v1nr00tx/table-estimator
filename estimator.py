# estimator.py
import re
import pandas as pd
import math

def parse_create_table(ddl_text):
    """
    Extrai o bloco de colunas de dentro do CREATE TABLE.
    """
    ddl_upper = ddl_text.upper()
    
    # Tenta encontrar CREATE TABLE ... (...);
    match = re.search(r'CREATE\s+TABLE\s+[\w."]+\s*\((.*?)\)\s*;', ddl_upper, re.DOTALL)
    if not match:
        # Tenta encontrar CREATE TABLE ... (...) sem o ;
        match = re.search(r'CREATE\s+TABLE\s+[\w."]+\s*\((.*?)\)', ddl_upper, re.DOTALL)
    
    if not match:
        raise ValueError("Não foi possível encontrar um bloco CREATE TABLE válido no DDL.")
    
    # Bloco interno: "col1 TIPO, col2 TIPO, CONSTRAINT..."
    inner_block = match.group(1)
    
    # Remove constraints (PRIMARY KEY, FOREIGN KEY, CHECK) para focar nas colunas
    inner_block = re.sub(r'CONSTRAINT\s+.*?(,|\n|$)', '', inner_block, flags=re.IGNORECASE | re.DOTALL)
    inner_block = re.sub(r'(PRIMARY\s+KEY|UNIQUE|NOT\s+NULL|CHECK\s*\(.*?\)|REFERENCES\s+.*?(,|\n|$))', '', inner_block, flags=re.IGNORECASE)

    lines = [l.strip().rstrip(',') for l in inner_block.splitlines() if l.strip()]
    return lines


def get_avg_byte_size(col_type, col_params):
    """
    Estima o tamanho médio em bytes para um tipo de dado Oracle.
    """
    col_type = col_type.upper()
    
    # 1. VARCHAR2, CHAR, NVARCHAR2
    if "VARCHAR" in col_type or "CHAR" in col_type:
        try:
            # Pega o tamanho: VARCHAR2(100 CHAR) -> 100
            size = int(re.match(r'(\d+)', col_params).group(1))
            # Suposição: VARCHAR usa 50% em média, CHAR usa 100%
            avg_size = math.ceil(size * 0.5) if "VARCHAR" in col_type else size
            return avg_size
        except:
            return 1 # CHAR(1)
            
    # 2. NUMBER
    if "NUMBER" in col_type:
        if not col_params:
            return 22 # NUMBER sem precisão (máx)
        try:
            # Pega a precisão: NUMBER(10, 2) -> 10
            p = int(re.match(r'(\d+)', col_params).group(1))
            # Fórmula de armazenamento do Oracle: round(p/2) + 1 byte
            return math.ceil(p / 2) + 1
        except:
            return 22 # Fallback
    
    # 3. DATE
    if "DATE" in col_type:
        return 7
    
    # 4. TIMESTAMP
    if "TIMESTAMP" in col_type:
        if "TIME ZONE" in col_type:
            return 13
        return 11
    
    # 5. LOBs (CLOB, BLOB, NCLOB)
    if "LOB" in col_type:
        # Suposição: 10KB em média. Ajuste aqui se necessário.
        return 10240
    
    # 6. RAW
    if "RAW" in col_type:
        try:
            return int(col_params)
        except:
            return 16 # Ex: SYS_GUID
            
    # 7. FLOAT
    if "FLOAT" in col_type:
        return 22
        
    return 8 # Default para tipos desconhecidos (ex: BINARY_FLOAT, etc.)


def analyze_ddl(ddl_text):
    """
    Recebe o DDL, extrai colunas e cria o DataFrame de análise.
    """
    lines = parse_create_table(ddl_text)
    cols = []
    
    # Regex para capturar: "COL_NAME" TIPO(params)
    col_regex = re.compile(r'^\s*"?([A-Z0-9_]+)"?\s+([A-Z0-9_]+)(?:\s*\((.*?)\))?', re.IGNORECASE)
    
    for line in lines:
        match = col_regex.match(line)
        if match:
            col_name = match.group(1).upper()
            col_type = match.group(2).upper()
            col_params = match.group(3)
            
            avg_size = get_avg_byte_size(col_type, col_params)
            
            # Adiciona overhead de 1 byte por coluna
            avg_size_with_overhead = avg_size + 1 
            
            cols.append({
                "Coluna": col_name,
                "Tipo": f"{col_type}({col_params})" if col_params else col_type,
                "Tam. Médio (bytes)": avg_size_with_overhead
            })
    
    if not cols:
        raise ValueError("Nenhuma coluna válida foi encontrada no DDL. Verifique se o DDL está correto e não é apenas uma constraint.")

    df_cols = pd.DataFrame(cols)
    # Adiciona 3 bytes de cabeçalho de linha
    total_row_size = df_cols["Tam. Médio (bytes)"].sum() + 3
    
    # Adiciona linha de Total
    total_row = pd.DataFrame({
        "Coluna": ["**Tamanho Médio por Linha (bruto)**"],
        "Tipo": [""],
        "Tam. Médio (bytes)": [f"**{total_row_size:,.0f}**"]
    })
    
    df_cols = pd.concat([df_cols, total_row], ignore_index=True)
    df_cols["Tam. Médio (bytes)"] = df_cols["Tam. Médio (bytes)"].apply(lambda x: f"{x:,.0f}" if isinstance(x, (int, float)) else x)

    # Armazena o valor numérico para o próximo cálculo
    df_cols.attrs['total_row_size'] = total_row_size
    
    return df_cols


def calculate_growth(df_colunas, inserts_por_dia, retencao_dias, fator_index, compressao):
    """
    Calcula a projeção de crescimento e adiciona os fatores finais ao df_colunas.
    """
    
    # 1. Obter tamanho final da linha
    row_size_bytes_raw = df_colunas.attrs['total_row_size']
    
    # Aplica Fator de Índice (para índices) e Compressão
    row_size_bytes_final = (row_size_bytes_raw * fator_index) * (1.0 - compressao) # Se compressao=0.7, multiplica por 0.3
    # Correção: O usuário usou "0.7" como "reduz para 70%".
    row_size_bytes_final = (row_size_bytes_raw * fator_index) * compressao
    
    # 2. Montar DataFrame de Projeção
    records_dia = inserts_por_dia
    records_mes = inserts_por_dia * 30
    records_ano = inserts_por_dia * 365
    
    periods = ["Por Dia", "Por Mês (30d)", "Por Ano (365d)"]
    records = [records_dia, records_mes, records_ano]
    
    # Adiciona a linha de Retenção Total (se houver)
    if retencao_dias > 0:
        periods.append(f"**Total na Retenção ({retencao_dias:,.0f} dias)**")
        records.append(inserts_por_dia * retencao_dias)
    else:
        # Se retenção for 0, projeta para 5 anos
        periods.append("Em 5 Anos (sem expurgo)")
        records.append(records_ano * 5)

    data = []
    for period, num_records in zip(periods, records):
        total_bytes = num_records * row_size_bytes_final
        data.append({
            "Período": period,
            "Registros": f"{num_records:,.0f}",
            "Tamanho (MB)": f"{(total_bytes / (1024**2)):,.2f}",
            "Tamanho (GB)": f"{(total_bytes / (1024**3)):,.2f}",
            "Tamanho (TB)": f"{(total_bytes / (1024**4)):,.2f}",
        })
                
    df_periodos = pd.DataFrame(data)
    
    # 3. Adicionar detalhes finais ao df_colunas
    # (Ocultado para simplificar, o total bruto já está lá)
    # Vamos adicionar os fatores para clareza
    
    fator_rows = [
        {"Coluna": "Fator Índice Aplicado", "Tipo": "Multiplica o tam. bruto", "Tam. Médio (bytes)": f"x {fator_index}"},
        {"Coluna": "Fator Compressão Aplicado", "Tipo": "Multiplica o resultado", "Tam. Médio (bytes)": f"x {compressao}"},
        {"Coluna": "**Tamanho Final por Linha (estimado)**", "Tipo": "Bruto * Índice * Compressão", "Tam. Médio (bytes)": f"**{row_size_bytes_final:,.2f}**"}
    ]
    
    df_colunas_final = pd.concat([df_colunas, pd.DataFrame(fator_rows)], ignore_index=True)
    
    return df_colunas_final, df_periodos