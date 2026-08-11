# AnalisedeDados_Claude

Diagnóstico e limpeza automática de uma planilha de vendas (datas em formatos
mistos, capitalização inconsistente, status fora do padrão, valores ausentes
e duplicatas), com um app Streamlit para o usuário subir o próprio CSV e
baixar o resultado limpo.

## Estrutura

```
app.py                  # app Streamlit (upload -> diagnóstico -> limpeza -> validação -> download)
requirements.txt
data/
  raw/                  # CSV original, como recebido
  processed/            # saída gerada pelo script de limpeza (CSV limpo + relatório)
scripts/
  limpeza_core.py        # normalização e limpeza (datas, capitalização, status, duplicatas...)
  diagnostico_core.py     # contagem de inconsistências antes da limpeza
  validacoes_core.py     # checagens que confirmam que a limpeza funcionou
  limpar_planilha_vendas.py  # CLI: aplica a limpeza em data/raw -> data/processed
tests/
  test_planilha_vendas_limpa.py
```

## Uso

Instalar dependências:

```
pip install -r requirements.txt
```

Rodar a limpeza via linha de comando:

```
python3 scripts/limpar_planilha_vendas.py
```

Rodar os testes:

```
python3 -m unittest tests/test_planilha_vendas_limpa.py -v
```

Rodar o app:

```
streamlit run app.py
```
