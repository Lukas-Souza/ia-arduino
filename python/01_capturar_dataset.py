
import time

import cv2

import config


def contar(classe: str) -> int:
    pasta = config.DATASET_DIR / classe
    return len(list(pasta.glob("*.jpg")))


def salvar(frame, classe: str) -> None:
    pasta = config.DATASET_DIR / classe
    pasta.mkdir(parents=True, exist_ok=True)
    nome = f"{classe}_{int(time.time() * 1000)}.jpg"
    cv2.imwrite(str(pasta / nome), frame)


def main() -> None:
    for c in config.CLASSES:
        (config.DATASET_DIR / c).mkdir(parents=True, exist_ok=True)

    cap = cv2.VideoCapture(config.CAMERA_INDEX)
    if not cap.isOpened():
        raise SystemExit("Não consegui abrir a câmera. Tente mudar CAMERA_INDEX em config.py.")

    print("L = salvar LEVE | P = salvar PESADO | Q = sair")
    aviso_ate = 0.0
    aviso = ""

    while True:
        ok, frame = cap.read()
        if not ok:
            print("Falha ao ler a câmera.")
            break

        vis = frame.copy()
        texto = f"leve: {contar('leve')}   pesado: {contar('pesado')}   [L] [P] [Q]"
        cv2.rectangle(vis, (0, 0), (vis.shape[1], 32), (0, 0, 0), -1)
        cv2.putText(vis, texto, (10, 22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
        if time.time() < aviso_ate:
            cv2.putText(vis, aviso, (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        cv2.imshow("Captura de dataset", vis)
        tecla = cv2.waitKey(1) & 0xFF

        if tecla in (ord("l"), ord("L")):
            salvar(frame, "leve")
            aviso, aviso_ate = "salvo: LEVE", time.time() + 0.5
        elif tecla in (ord("p"), ord("P")):
            salvar(frame, "pesado")
            aviso, aviso_ate = "salvo: PESADO", time.time() + 0.5
        elif tecla in (ord("q"), ord("Q")):
            break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
