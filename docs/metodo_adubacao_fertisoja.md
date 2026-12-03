# Método de adubação do FertiSoja

Este documento descreve a lógica que o FertiSoja usa para chegar às doses de P₂O₅, K₂O, S e Mo para soja, conforme o Manual de Calagem e Adubação para os Estados do RS e de SC (CQFS-RS/SC, 2016). Serve de referência para reproduzir a mesma conta em outro projeto, como o FertiCalc.

O cálculo fica em `app/adubacao/recomendacao.py`. As mensagens de cada método ficam em `app/adubacao/estrategia.py`.

## 1. Entradas (`EntradaSoja`)

- `p_class`, `k_class`: classe do teor de P e K no solo (`muito baixo`, `baixo`, `medio`, `alto` ou `muito alto`). Os acentos são removidos e o texto vai para minúsculas. Um valor não reconhecido é tratado como `medio`.
- `produtividade`: expectativa de rendimento, em t/ha.
- `cultivo`: 1 para o 1º cultivo e 2 para o 2º.
- `argila_pct`, `ctc`: identificam solos em que a correção total deve ser evitada (item 4).
- `teor_s_mg_dm3`, `ph_agua`: decidem a recomendação de S e de Mo.
- `correcao_gradual`: `True` quando o usuário escolhe "Duas safras".

As classes de P e K vêm de `app/analise/diagnostico.py`:

- P pela Tabela 6.4 (grupo 2, conforme a classe de argila);
- K pela Tabela 6.9 (conforme a faixa de CTC).

## 2. Doses-base

**Manutenção (Tabela 6.1.2).** Base de 3 t/ha, mais 15 kg de P₂O₅ e 25 kg de K₂O por tonelada adicional:

```
extra = max(0, produtividade - 3)
manutencao_P2O5 = 45 + 15 * extra
manutencao_K2O  = 75 + 25 * extra
```

**Reposição (Tabela 6.1.3).** Exportação pelos grãos:

```
reposicao_P2O5 = 14 * produtividade
reposicao_K2O  = 20 * produtividade
```

**Correção total (Tabela 6.1.1):**

| Classe      | P₂O₅ (kg/ha) | K₂O (kg/ha) |
| ----------- | ------------ | ----------- |
| Muito baixo | 160          | 120         |
| Baixo       | 80           | 60          |
| Médio       | 40           | 30          |

**Correção gradual.** É feita em duas safras: 2/3 da correção no 1º cultivo e 1/3 no 2º. As parcelas seguem os valores já arredondados da tabela da soja (item 6.1.18):

| Classe      | P₂O₅ 1º / 2º cultivo | K₂O 1º / 2º cultivo |
| ----------- | -------------------- | ------------------- |
| Muito baixo | 110 / 50             | 80 / 40             |
| Baixo       | 50 / 30              | 40 / 20             |

## 3. Dose por classe e cultivo

| Classe      | 1º cultivo                                   | 2º cultivo                             |
| ----------- | -------------------------------------------- | -------------------------------------- |
| Muito baixo | correção total (ou 1ª parcela) + manutenção  | manutenção (ou 2ª parcela + manutenção) |
| Baixo       | correção total (ou 1ª parcela) + manutenção  | manutenção (ou 2ª parcela + manutenção) |
| Médio       | correção do nível Médio + manutenção         | manutenção                             |
| Alto        | manutenção                                   | manutenção                             |
| Muito alto  | 0                                            | o menor valor entre manutenção e reposição |

No nível Médio, a correção nunca é parcelada.

Com 3 t/ha e "Duas safras", as doses reproduzem a tabela da soja do Manual. Nos níveis Muito baixo e Baixo, essa tabela já traz a correção gradual: 2/3 no 1º cultivo e 1/3 no 2º.

| Classe      | P₂O₅ 1º / 2º | K₂O 1º / 2º |
| ----------- | ------------ | ----------- |
| Muito baixo | 155 / 95     | 155 / 115   |
| Baixo       | 95 / 75      | 115 / 95    |
| Médio       | 85 / 45      | 105 / 75    |
| Alto        | 45 / 45      | 75 / 75     |

As doses de P₂O₅ e K₂O são arredondadas para múltiplos de 5 kg/ha: `round(valor / 5) * 5`.

## 4. Correção total em solos restritos

Quando a argila é menor que 20% ou a CTC é menor que 7,5 cmolc/dm³, o Manual recomenda evitar a correção total, por risco de lixiviação e de salinidade. Nesses solos:

- a interface já seleciona "Duas safras";
- se o usuário mudar para "Correção total" com P ou K em nível Muito baixo ou Baixo, aparece um alerta.

## 5. K₂O na linha

```
K2O_linha = min(K2O_total, 80)
K2O_lanco = max(0, K2O_total - 80)
```

O excedente vai a lanço, antes da semeadura ou em cobertura.

## 6. Enxofre, molibdênio e cobalto

- **S-SO₄:** 20 kg/ha quando o teor de S é menor que 10 mg/dm³, que é o teor crítico para leguminosas (Tabela 6.11).
- **Mo:** 20 g/ha via semente quando o pH em água é menor que 5,5. O Manual indica 12 a 25 g/ha via semente ou 25 a 50 g/ha via foliar, quando houver sinais de deficiência de N.
- **Co:** só uma orientação, sem dose calculada: no máximo 3 g/ha, para evitar fitotoxidez.

## 7. Método escolhido na interface

- **Correção:** mostra a dose total do cultivo informado. Em "Duas safras", mostra as doses do 1º e do 2º cultivo.
- **Manutenção:** mostra a dose de manutenção. Avisa quando P ou K está em nível Muito baixo, Baixo ou Médio, porque nesses níveis o Manual indica correção.
- **Reposição:** mostra a dose de reposição. Avisa quando o nível não é Muito alto, que é o único nível para o qual o Manual prevê reposição.

A aba de fertilizantes usa como demanda as doses do método escolhido, junto com o S e o Mo. A função que calcula essa demanda é `demanda_fertilizantes`.
