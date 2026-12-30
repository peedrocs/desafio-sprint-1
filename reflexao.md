# Reflexão do Desafio 1

## 1. Qual decisão técnica você mudaria se fizesse o desafio de novo? Por quê?

Se eu fizesse o desafio de novo, mudaria o uso do crawler, e criaria as tabelas com SQL, como a estrutura delas já era conhecida, eu deixaria de gastar com o Crawler, e ficaria mais barato dado que ele é custoso de utilizar, com o SQL eu evitaria esse custo. No entanto eu teria que escrever manualmente as colunas

## 2. Em qual pergunta de perguntas_gabarito.csv a resposta gerada foi pior que a extrativa? O que explica a diferença?

Foi a P04, "Qual é o prazo para enviar uma nota fiscal de reembolso?". A versão gerada informou o prazo certo, de até 15 dias corridos após a data da despesa, mas deixou de fora que notas enviadas fora do prazo não são reembolsadas. A versão extrativa trouxe as duas informações, porque devolve o trecho inteiro da POL-006.

## 3. Qual permissão você removeu ou reduziu durante o desafio? O que mudou?

Não reduzi permissões durante o desafio, porque a política da role do Lambda já foi criada restrita: leitura só em `raw/`, gravação só em `trusted/` e `refined/`, e logs só no grupo da própria função. Confirmei o limite com o teste de acesso negado, em que a mesma role tentou `s3:DeleteObject` e recebeu `AccessDenied`.
