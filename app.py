# app.py
from flask import Flask, render_template, request, redirect, url_for, flash, get_flashed_messages
import pandas as pd
import os
from estimator import analyze_ddl, calculate_growth

app = Flask(__name__)
# Necessário para exibir mensagens de erro (flash)
app.secret_key = os.urandom(24)

def format_df_html(df):
    """Converte um DataFrame para uma tabela HTML bonita usando as classes do style.css"""
    return df.to_html(classes='tabela', border=0, index=False, escape=False)

@app.route('/')
def index():
    """Renderiza a página inicial"""
    # CORREÇÃO AQUI: Chama get_flashed_messages() diretamente
    messages = get_flashed_messages(category_filter=["error"])
    return render_template('index.html', error_messages=messages)

@app.route('/analisar', methods=['POST'])
def analisar():
    """Recebe o POST do formulário e processa a análise"""
    ddl_text = request.form.get('ddl_text')
    ddl_file = request.files.get('ddl_file')
    
    # --- 1. Validação de Entrada (Conforme solicitado) ---
    content = ""
    if ddl_text and ddl_file and ddl_file.filename:
        flash("Erro: Envie *apenas* o texto DDL ou o arquivo .sql, não ambos.", "error")
        return redirect(url_for('index'))
    
    if not ddl_text and (not ddl_file or not ddl_file.filename):
        flash("Erro: Você deve colar o DDL ou enviar um arquivo .sql.", "error")
        return redirect(url_for('index'))

    # --- 2. Obter Conteúdo do DDL ---
    if ddl_text:
        content = ddl_text
    elif ddl_file:
        try:
            content = ddl_file.read().decode('utf-8')
        except Exception as e:
            flash(f"Erro ao ler o arquivo: {e}", "error")
            return redirect(url_for('index'))

    try:
        # --- 3. Obter Parâmetros Numéricos ---
        inserts = float(request.form.get('inserts', 10000))
        retencao = float(request.form.get('retencao', 365))
        fator = float(request.form.get('fator', 1.2))
        compressao = float(request.form.get('compressao', 0.7))

        # --- 4. Executar Análise (do estimator.py) ---
        
        # Etapa A: Analisa colunas e tamanho bruto da linha
        df_colunas = analyze_ddl(content)
        
        # Etapa B: Calcula projeção de crescimento
        df_colunas_final, df_periodos = calculate_growth(
            df_colunas.copy(), inserts, retencao, fator, compressao
        )
        
        # --- 5. Renderizar Página de Resultado ---
        return render_template(
            'result.html',
            inserts_por_dia=f"{inserts:,.0f}",
            retencao_dias=f"{retencao:,.0f}",
            fator_index=fator,
            compressao=compressao,
            df_colunas=format_df_html(df_colunas_final),
            df_periodos=format_df_html(df_periodos)
        )

    except ValueError as e:
        # Captura erros de parsing (ex: "CREATE TABLE não encontrado")
        flash(f"Erro na análise: {e}", "error")
        return redirect(url_for('index'))
    except Exception as e:
        # Captura todos os outros erros
        flash(f"Um erro inesperado ocorreu: {e}", "error")
        return redirect(url_for('index'))

if __name__ == '__main__':
    # Roda em 0.0.0.0 para ser acessível de dentro do Docker
    app.run(host='0.0.0.0', port=5000, debug=True)