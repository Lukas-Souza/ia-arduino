# Radar Inteligente — Arduino Uno + Visão Computacional + IA

Radar de bancada que mede a velocidade de um veículo com **dois sensores infravermelho**, tira uma foto com a **webcam do notebook**, classifica o veículo como **leve** (sedan, esportivo...) ou **pesado** (caminhão, van...) com um modelo de IA treinado por você, e acende um **LED vermelho** se estiver em alta velocidade. O limite é diferente para cada classe.

```
[IR 1] ─┐
        ├─► Arduino Uno ──USB──► Notebook (Python)
[IR 2] ─┘     │  ▲                 ├─ lê a velocidade
              │  └── 'A' / 'O' ◄───┤ pega frames da webcam
              ▼                    ├─ modelo: leve ou pesado
        LED vermelho               └─ decide infração, registra CSV e foto
```

## Estrutura

```
radar_inteligente/
├── arduino/radar/radar.ino        firmware do Arduino
├── python/
│   ├── config.py                  todas as configurações
│   ├── 01_capturar_dataset.py     tira fotos pela webcam
│   ├── 02_treinar_modelo.py       treina o classificador
│   └── 03_radar.py                programa principal
├── requirements.txt
└── README.md
```

## 1. Montagem

| Peça | Ligação |
|---|---|
| Sensor IR 1 | OUT → pino **2**, VCC → 5V, GND → GND |
| Sensor IR 2 | OUT → pino **3**, VCC → 5V, GND → GND |
| Entradas de segregação | Sinais digitais ativos em HIGH → pinos **4** e **5** |
| Saída de segregação | Pino **13** fica HIGH por 1 s quando as entradas 4 e 5 ficam HIGH simultaneamente |
| LED vermelho | pino **8** → resistor 220 Ω → perna longa (+); perna curta (−) → GND |
| Arduino | cabo USB para o notebook |

As entradas 4 e 5 devem receber níveis digitais definidos (não as deixe flutuando). O pino 13 pode controlar um sinal lógico ou um driver apropriado; não ligue motores ou cargas de alta corrente diretamente ao Arduino.

**Posicionamento dos sensores**
- Coloque os dois sensores **alinhados, voltados para a pista**, a uma distância conhecida entre eles (sugestão: **10 cm**, em miniaturas). Meça com régua.
- O veículo passa primeiro pelo sensor 1, depois pelo 2.
- Os módulos tipo FC-51 detectam a poucos centímetros: deixe a pista a ~3–10 cm dos sensores e gire o potenciômetro do módulo até o LED do módulo acender só quando o carro passa na frente.

**Posicionamento da câmera**
- Fixe a câmera olhando para o ponto onde o veículo está quando passa pelo sensor 2.
- Use sempre a mesma posição, fundo e iluminação no treino e no uso final.

## 2. Instalar

1. Instale o **Arduino IDE**, abra `arduino/radar/radar.ino`, ajuste `DIST_CM` para a distância real entre os sensores, selecione *Arduino Uno* e a porta, e clique em **Carregar**.
   - Teste: abra o *Monitor Serial* (9600). Passe um objeto pelos dois sensores e veja aparecer `V,xx.xx`.
   - Se nunca aparecer nada, troque `FALLING` por `RISING` no `setup()` (seu módulo funciona invertido).
2. Instale o Python 3.10–3.12 e as dependências:
   ```
   pip install -r requirements.txt
   ```
   (Feche o Monitor Serial do Arduino IDE antes de rodar o Python — só um programa usa a porta por vez.)

## 3. Criar o dataset

```
cd python
python 01_capturar_dataset.py
```
Posicione um veículo na frente da câmera e pressione **L** (leve) ou **P** (pesado). Mire em **100–200 fotos por classe**, variando modelo, cor, posição e ângulo. Mantenha as duas classes com quantidades parecidas.

> Alternativa: baixe fotos de veículos (ex.: datasets públicos no Kaggle), coloque em `dataset/leve` e `dataset/pesado` e misture com algumas fotos da sua câmera. Fotos da sua câmera/cenário são as que mais melhoram o resultado no uso real.

## 4. Treinar o modelo

```
python 02_treinar_modelo.py
```
Usa transfer learning (MobileNetV2) com data augmentation e ajuste fino. Ao final mostra a matriz de confusão e a acurácia de validação, e salva `modelo/modelo_veiculos.keras`. Se a acurácia ficar baixa: mais fotos, mais variedade, e o mesmo fundo/iluminação do uso final.

## 5. Rodar o radar

```
python 03_radar.py
```
- Para forçar uma porta: `python 03_radar.py --porta COM3` (Windows) ou `--porta /dev/ttyACM0` (Linux).
- **Sem Arduino** (para testar o modelo e a interface): `python 03_radar.py --simular` e aperte **S** para simular uma passagem.
Se o TensorFlow estiver bloqueado pelo Windows, esse modo abre uma demonstração sem IA (classe fictícia LEVE, confiança 0%); o modo conectado continua exigindo o TensorFlow autorizado.

A cada passagem o programa mostra na tela e no terminal a classe, a confiança, a velocidade e se houve infração; grava `registros.csv` e salva a foto das infrações em `infracoes/`.

## 6. Calibração

- **Velocidade:** `v = DIST_CM / tempo`. Confira com um teste: passe o carrinho a uma velocidade conhecida (ex.: 20 cm em 0,5 s = 40 cm/s) e compare.
- **Alta velocidade:** o sketch aceita intervalos entre sensores de até 100 µs (ajustável por `DT_MIN_US`); pulsos mais curtos são descartados como ruído.
- **Limites:** edite `LIMITES_CMS` em `python/config.py` (por exemplo leve 50 cm/s, pesado 35 cm/s).
- **Escala:** `ESCALA` em `config.py` só serve para exibir um km/h equivalente (miniatura 1:64 → 64). Para veículos reais use 1.
- **Modo autônomo:** se quiser que o LED funcione sem o notebook, coloque `MODO_AUTONOMO = true` no `.ino` (usa um limite único).

## Problemas comuns

| Sintoma | Causa provável / solução |
|---|---|
| Nunca aparece `V,...` | Sensores trocados/mal alinhados; ajuste o potenciômetro; teste `RISING` |
| Velocidades absurdas | `DIST_CM` errado, ou o carro acionou os sensores fora de ordem |
| `Nenhuma porta serial encontrada` | Cabo USB só de carga, driver CH340 ausente, ou Monitor Serial aberto |
| Câmera não abre | Mude `CAMERA_INDEX` para 1; feche outros apps que usam a câmera |
| Modelo erra muito | Poucas fotos, fundo/luz diferentes do treino, classes desequilibradas |

## Ideias de evolução

- Detectar o veículo com YOLO e classificar só o recorte.
- Mais classes (moto, ônibus, caminhão).
- Placar/dashboard com os dados de `registros.csv`.
