# FertiSoja

Aplicativo desktop em Python e CustomTkinter que interpreta análises de solo e recomenda calagem e adubação para soja, conforme o Manual de Calagem e Adubação para os Estados do RS e de SC (CQFS-RS/SC, 2016). Gera laudos em PNG A4.

## Instalação e execução

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python3 main.py
```

No Windows, ative o ambiente com `.venv\Scripts\activate` e use `python` no lugar de `python3`.

## Estrutura

```
main.py                   ponto de entrada
app/
  main.py                 inicia a aplicação
  sessao.py               estado e cálculos da sessão (sem interface)
  preferencias.py         preferências do usuário (tema claro/escuro)
  recursos.py             caminhos de assets e configuração (funciona também no executável)
  util.py                 normalização de texto e leitura de números
  analise/diagnostico.py  classes de argila, CTC, MO, macro e micronutrientes
  calagem/recomendacao.py necessidade de calcário (SMP, V% e equação polinomial)
  adubacao/
    recomendacao.py       doses de P₂O₅, K₂O, S e Mo
    estrategia.py         correção, manutenção, reposição e mensagens técnicas
    fertilizantes.py      cálculo de formulados, fertilizantes individuais e modo misto
  resultados/consolidacao.py  quantidades por hectare e para a área total
  exportacao/
    laudo.py              geração do laudo PNG A4
    email.py              envio do laudo por e-mail
  ui/
    aplicacao.py          janela principal: menu lateral, cabeçalho e barra de status
    tema.py               cores (claro/escuro), fontes e ícones
    widgets.py            cards, campos, indicadores e demais componentes
    sobre.py              janela Sobre / boas-vindas
    paginas/              uma página da interface por arquivo
assets/                   imagens e ícone
config/                   configuração de e-mail (.env)
docs/                     Manual CQFS-RS/SC 2016, guia de design e descrição do método de adubação
FertiSoja.spec            empacotamento com PyInstaller
```

## Envio por e-mail

O envio de laudos por e-mail é opcional. Para habilitá-lo, copie `config/.env.example` para `config/.env` e preencha os dados SMTP. O arquivo `config/.env` é ignorado pelo Git.

## Executável

```bash
pyinstaller FertiSoja.spec
```
