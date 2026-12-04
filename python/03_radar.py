
import argparse
import csv
import random
import time
from collections import deque
from datetime import datetime

import cv2
import numpy as np

import config

EXIBIR_SEGUNDOS = 6.0


class TensorFlowUnavailableError(RuntimeError):
    pass


def achar_porta():
    from serial.tools import list_ports

    portas = list(list_ports.comports())
    for p in portas:
        desc = f"{p.description} {p.manufacturer}".lower()
        if any(k in desc for k in ("arduino", "ch340", "usb serial", "usb-serial", "acm")):
            return p.device
    return portas[0].device if portas else None


def abrir_serial(porta):
    import serial

    porta = porta or config.PORTA_SERIAL or achar_porta()
    if not porta:
        raise SystemExit("Nenhuma porta serial encontrada. Conecte o Arduino ou use --simular.")
    print(f"Conectando ao Arduino em {porta}...")
    ser = serial.Serial(porta, config.BAUD, timeout=0.05)
    time.sleep(2.0)  # o Arduino reinicia ao abrir a serial
    ser.reset_input_buffer()
    return ser


def carregar_modelo():
    if not config.MODELO_PATH.exists():
        raise SystemExit(
            f"Modelo não encontrado em {config.MODELO_PATH}.\n"
            "Rode 01_capturar_dataset.py e 02_treinar_modelo.py primeiro."
        )
    try:
        import tensorflow as tf
    except ImportError as exc:
        raise TensorFlowUnavailableError(
            "TensorFlow não pôde ser carregado. Verifique a instalação ou peça ao "
            "administrador para autorizar a DLL bloqueada pelo Controle de Aplicativo."
        ) from exc
    return tf.keras.models.load_model(str(config.MODELO_PATH))


def classificar(modelo, frames):
    """Retorna (classe, confiança) usando a média das probabilidades dos frames."""
    if modelo is None:
        return "leve", 0.0
    lote = np.stack(
        [cv2.resize(cv2.cvtColor(f, cv2.COLOR_BGR2RGB), config.IMG_SIZE) for f in frames]
    ).astype("float32")
    p_pesado = float(modelo.predict(lote, verbose=0).mean())
    if p_pesado >= 0.5:
        return "pesado", p_pesado
    return "leve", 1.0 - p_pesado


def registrar(velocidade, classe, conf, limite, infracao):
    novo = not config.LOG_CSV.exists()
    with open(config.LOG_CSV, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if novo:
            w.writerow(["data_hora", "velocidade_cm_s", "classe", "confianca", "limite_cm_s", "infracao"])
        w.writerow([datetime.now().isoformat(timespec="seconds"), f"{velocidade:.1f}",
                    classe, f"{conf:.2f}", limite, int(infracao)])


def desenhar(frame, ultimo):
    h, w = frame.shape[:2]
    cv2.rectangle(frame, (0, 0), (w, 30), (0, 0, 0), -1)
    titulo = "RADAR INTELIGENTE | DEMO SEM IA | Q = sair" if ultimo and ultimo["demo_sem_modelo"] else \
        "RADAR INTELIGENTE  |  Q = sair"
    cv2.putText(frame, titulo, (10, 21),
                cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1)
    if ultimo and time.time() - ultimo["t"] < EXIBIR_SEGUNDOS:
        cor = (0, 0, 255) if ultimo["infracao"] else (0, 180, 0)
        cv2.rectangle(frame, (0, h - 95), (w, h), (0, 0, 0), -1)
        classe_texto = "LEVE (DEMO)" if ultimo["demo_sem_modelo"] else \
            f"{ultimo['classe'].upper()} ({ultimo['conf']:.0%})"
        l1 = f"{classe_texto}   {ultimo['v']:.1f} cm/s"
        l2 = f"~{ultimo['kmh']:.0f} km/h na escala 1:{config.ESCALA}   limite {ultimo['limite']:.0f} cm/s"
        l3 = "ALTA VELOCIDADE!" if ultimo["infracao"] else "velocidade ok"
        cv2.putText(frame, l1, (10, h - 68), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.putText(frame, l2, (10, h - 42), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        cv2.putText(frame, l3, (10, h - 14), cv2.FONT_HERSHEY_SIMPLEX, 0.8, cor, 2)
    return frame


def processar(velocidade, buffer, modelo, ser):
    frames = list(buffer)
    classe, conf = classificar(modelo, frames)
    limite = config.LIMITES_CMS[classe]
    infracao = velocidade > limite
    kmh = velocidade * config.ESCALA * 0.036  # cm/s -> km/h na escala

    if ser:
        ser.write(b"A" if infracao else b"O")
    if infracao:
        config.INFRACOES_DIR.mkdir(parents=True, exist_ok=True)
        nome = datetime.now().strftime("%Y%m%d_%H%M%S") + f"_{classe}_{velocidade:.0f}cms.jpg"
        cv2.imwrite(str(config.INFRACOES_DIR / nome), frames[-1])
    registrar(velocidade, classe, conf, limite, infracao)

    etiqueta = "LEVE (DEMO SEM IA)" if modelo is None else f"{classe.upper():6s} ({conf:.0%})"
    print(f"[{datetime.now():%H:%M:%S}] {etiqueta} "
          f"{velocidade:6.1f} cm/s | limite {limite:.0f} | "
          f"{'ALTA VELOCIDADE' if infracao else 'ok'}")
    return dict(t=time.time(), v=velocidade, classe=classe, conf=conf,
                limite=limite, infracao=infracao, kmh=kmh,
                demo_sem_modelo=modelo is None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--porta", help="porta serial do Arduino (ex.: COM3)")
    ap.add_argument("--simular", action="store_true", help="roda sem Arduino (tecla S)")
    args = ap.parse_args()

    try:
        modelo = carregar_modelo()
    except TensorFlowUnavailableError as exc:
        if not args.simular:
            raise SystemExit(str(exc)) from exc
        modelo = None
        print(f"Aviso: {exc}")
        print("Simulação sem IA: classe LEVE fictícia e confiança 0%.")
    ser = None if args.simular else abrir_serial(args.porta)

    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        raise SystemExit("Não consegui abrir a câmera. Ajuste CAMERA_INDEX em config.py.")

    buffer = deque(maxlen=config.FRAMES_PARA_MEDIA)
    ultimo = None
    print("Radar ligado. Aguardando veículos...")

    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                print("Falha ao ler a câmera.")
                break
            buffer.append(frame.copy())

            velocidade = None
            if ser is not None:
                linha = ser.readline().decode(errors="ignore").strip()
                if linha.startswith("V,"):
                    try:
                        velocidade = float(linha.split(",")[1])
                    except ValueError:
                        pass

            tecla = cv2.waitKey(1) & 0xFF
            if tecla in (ord("q"), ord("Q")):
                break
            if args.simular and tecla in (ord("s"), ord("S")):
                velocidade = random.uniform(20, 80)

            if velocidade is not None and len(buffer) > 0:
                ultimo = processar(velocidade, buffer, modelo, ser)

            cv2.imshow("Radar Inteligente", desenhar(frame, ultimo))
    finally:
        cap.release()
        cv2.destroyAllWindows()
        if ser:
            ser.close()


if __name__ == "__main__":
    main()
