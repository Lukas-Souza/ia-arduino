
import argparse

import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models

import config


def carregar_dados(batch: int):
    kwargs = dict(
        directory=str(config.DATASET_DIR),
        labels="inferred",
        label_mode="binary",
        class_names=config.CLASSES,  # leve=0, pesado=1
        image_size=config.IMG_SIZE,
        batch_size=batch,
        validation_split=0.2,
        seed=42,
    )
    treino = tf.keras.utils.image_dataset_from_directory(subset="training", **kwargs)
    val = tf.keras.utils.image_dataset_from_directory(subset="validation", **kwargs)
    return treino.prefetch(tf.data.AUTOTUNE), val.prefetch(tf.data.AUTOTUNE)


def contar_por_classe():
    return [len(list((config.DATASET_DIR / c).glob("*.jpg"))) for c in config.CLASSES]


def construir_modelo():
    aumento = tf.keras.Sequential(
        [
            layers.RandomFlip("horizontal"),
            layers.RandomRotation(0.05),
            layers.RandomZoom(0.1),
            layers.RandomContrast(0.15),
            layers.RandomBrightness(0.15, value_range=(0, 255)),
        ],
        name="aumento_de_dados",
    )
    base = tf.keras.applications.MobileNetV2(
        input_shape=config.IMG_SIZE + (3,), include_top=False, weights="imagenet"
    )
    base.trainable = False

    entrada = layers.Input(shape=config.IMG_SIZE + (3,))
    x = aumento(entrada)                              # só atua no treino
    x = layers.Rescaling(1 / 127.5, offset=-1)(x)     # = preprocess_input do MobileNetV2
    x = base(x, training=False)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dropout(0.3)(x)
    saida = layers.Dense(1, activation="sigmoid")(x)
    return models.Model(entrada, saida), base


def avaliar(modelo, val):
    y_true, y_pred = [], []
    for imgs, labels in val:
        p = modelo.predict(imgs, verbose=0).ravel()
        y_pred.extend((p >= 0.5).astype(int))
        y_true.extend(labels.numpy().ravel().astype(int))
    y_true, y_pred = np.array(y_true), np.array(y_pred)
    print("\nMatriz de confusão (linhas = real, colunas = previsto)")
    print(f"{'':>10}{config.CLASSES[0]:>10}{config.CLASSES[1]:>10}")
    for i, nome in enumerate(config.CLASSES):
        linha = [int(((y_true == i) & (y_pred == j)).sum()) for j in (0, 1)]
        print(f"{nome:>10}{linha[0]:>10}{linha[1]:>10}")
    print(f"Acurácia na validação: {(y_true == y_pred).mean():.1%}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--epocas", type=int, default=10)
    ap.add_argument("--ajuste-fino", type=int, default=5, help="épocas de fine-tuning (0 desliga)")
    ap.add_argument("--batch", type=int, default=16)
    args = ap.parse_args()

    n_leve, n_pesado = contar_por_classe()
    print(f"Imagens: leve={n_leve} pesado={n_pesado}")
    if min(n_leve, n_pesado) < 20:
        raise SystemExit("Poucas imagens. Rode 01_capturar_dataset.py (ideal: 100+ por classe).")

    treino, val = carregar_dados(args.batch)
    modelo, base = construir_modelo()

    # compensa desequilíbrio entre as classes
    total = n_leve + n_pesado
    pesos = {0: total / (2 * n_leve), 1: total / (2 * n_pesado)}

    config.MODELO_PATH.parent.mkdir(parents=True, exist_ok=True)
    callbacks = [
        tf.keras.callbacks.ModelCheckpoint(
            str(config.MODELO_PATH), monitor="val_accuracy", save_best_only=True
        ),
        tf.keras.callbacks.EarlyStopping(
            monitor="val_accuracy", patience=4, restore_best_weights=True
        ),
    ]

    print("\n== Fase 1: treinando só a cabeça do modelo ==")
    modelo.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
                   loss="binary_crossentropy", metrics=["accuracy"])
    modelo.fit(treino, validation_data=val, epochs=args.epocas,
               class_weight=pesos, callbacks=callbacks)

    if args.ajuste_fino > 0:
        print("\n== Fase 2: ajuste fino das últimas camadas ==")
        base.trainable = True
        for camada in base.layers[:-30]:
            camada.trainable = False
        modelo.compile(optimizer=tf.keras.optimizers.Adam(1e-5),
                       loss="binary_crossentropy", metrics=["accuracy"])
        modelo.fit(treino, validation_data=val, epochs=args.ajuste_fino,
                   class_weight=pesos, callbacks=callbacks)

    modelo = tf.keras.models.load_model(str(config.MODELO_PATH))
    avaliar(modelo, val)
    print(f"\nModelo salvo em: {config.MODELO_PATH}")


if __name__ == "__main__":
    main()
