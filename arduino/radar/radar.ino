/*
  RADAR INTELIGENTE - firmware do Arduino Uno

  Função:
    - Mede o tempo que o veículo leva entre o sensor IR 1 e o sensor IR 2.
    - Calcula a velocidade (cm/s) = DIST_CM / tempo.
    - Envia pela Serial a linha:  V,<velocidade_cm_s>
    - O notebook (Python) classifica o veículo (leve/pesado) e responde:
        'A' -> alerta (acima do limite)  -> LED acende por 2 s
        'O' -> ok                        -> LED continua apagado

  Ligações:
    Sensor IR 1: OUT -> pino 2 | VCC -> 5V | GND -> GND
    Sensor IR 2: OUT -> pino 3 | VCC -> 5V | GND -> GND
    Entradas de segregação: pinos 4 e 5 (HIGH quando detectam)
    Saída de segregação: pino 13 (pulso HIGH de 1 s quando ambas as entradas estão HIGH)
    LED vermelho: pino 8 -> resistor 220 ohm -> perna longa (+) do LED
                  perna curta (-) do LED -> GND

  Observação: módulos IR tipo FC-51 / TCRT5000 (com comparador) mantêm a saída
  em HIGH e vão para LOW quando detectam um objeto -> usamos borda FALLING.
  Se o seu módulo funcionar ao contrário, troque FALLING por RISING.
*/

// ---------------- CONFIGURAÇÕES (ajuste!) ----------------
const float DIST_CM = 10.0;            // distância entre os dois sensores, em cm
const bool  MODO_AUTONOMO = false;     // true = o Arduino decide sozinho (sem Python)
const float LIMITE_AUTONOMO_CMS = 50;  // usado só se MODO_AUTONOMO = true
const unsigned long TEMPO_LED_MS = 2000;
const unsigned long TIMEOUT_US   = 2000000UL;  // desiste se o 2º sensor não disparar em 2 s
const unsigned long DT_MIN_US    = 100UL;      // aceita passagens mais rápidas; rejeita pulsos menores que 100 us
const unsigned long TEMPO_SEGREGACAO_MS = 1000UL;
// ----------------------------------------------------------

const byte PIN_S1  = 2;
const byte PIN_S2  = 3;
const byte PIN_LED = 8;
const byte PIN_ENTRADA_SEG_1 = 4;
const byte PIN_ENTRADA_SEG_2 = 5;
const byte PIN_SAIDA_SEG = 13;

volatile unsigned long t1 = 0;
volatile unsigned long t2 = 0;
unsigned long ledAte = 0;
unsigned long saidaSegregacaoAte = 0;
bool condicaoSegregacaoAnterior = false;
bool saidaSegregacaoAtiva = false;

void isrS1() {
  if (t1 == 0) t1 = micros();
}

void isrS2() {
  if (t1 != 0 && t2 == 0) t2 = micros();
}

void resetMedicao() {
  noInterrupts();
  t1 = 0;
  t2 = 0;
  interrupts();
}

void acendeLed() {
  digitalWrite(PIN_LED, HIGH);
  ledAte = millis() + TEMPO_LED_MS;
}

void setup() {
  Serial.begin(9600);
  pinMode(PIN_S1, INPUT);
  pinMode(PIN_S2, INPUT);
  pinMode(PIN_LED, OUTPUT);
  pinMode(PIN_ENTRADA_SEG_1, INPUT);
  pinMode(PIN_ENTRADA_SEG_2, INPUT);
  pinMode(PIN_SAIDA_SEG, OUTPUT);
  digitalWrite(PIN_LED, LOW);
  digitalWrite(PIN_SAIDA_SEG, LOW);

  attachInterrupt(digitalPinToInterrupt(PIN_S1), isrS1, FALLING);
  attachInterrupt(digitalPinToInterrupt(PIN_S2), isrS2, FALLING);

  Serial.println("PRONTO");
}

void loop() {
  bool condicaoSegregacao =
      digitalRead(PIN_ENTRADA_SEG_1) == HIGH &&
      digitalRead(PIN_ENTRADA_SEG_2) == HIGH;

  if (condicaoSegregacao && !condicaoSegregacaoAnterior) {
    digitalWrite(PIN_SAIDA_SEG, HIGH);
    saidaSegregacaoAte = millis() + TEMPO_SEGREGACAO_MS;
    saidaSegregacaoAtiva = true;
  }
  condicaoSegregacaoAnterior = condicaoSegregacao;

  if (saidaSegregacaoAtiva &&
      (long)(millis() - saidaSegregacaoAte) >= 0) {
    digitalWrite(PIN_SAIDA_SEG, LOW);
    saidaSegregacaoAtiva = false;
  }

  // copia atômica dos tempos
  noInterrupts();
  unsigned long a = t1;
  unsigned long b = t2;
  interrupts();

  if (a != 0 && b != 0) {
    unsigned long dt = b - a;  // micros() overflow é tratado pela subtração sem sinal
    if (dt >= DT_MIN_US) {
      float v = DIST_CM / (dt / 1000000.0);  // cm/s
      Serial.print("V,");
      Serial.println(v, 2);
      if (MODO_AUTONOMO && v > LIMITE_AUTONOMO_CMS) acendeLed();
    }
    resetMedicao();
  } else if (a != 0 && (micros() - a) > TIMEOUT_US) {
    resetMedicao();  // leitura incompleta (ex.: só o sensor 1 disparou)
  }

  // comandos vindos do Python
  while (Serial.available() > 0) {
    char c = Serial.read();
    if (c == 'A') acendeLed();
    // 'O' = ok, nada a fazer
  }

  // apaga o LED depois do tempo
  if (ledAte != 0 && millis() > ledAte) {
    digitalWrite(PIN_LED, LOW);
    ledAte = 0;
  }
}
