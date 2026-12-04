"""Configurações centrais do projeto Radar Inteligente."""
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATASET_DIR = BASE_DIR / "dataset"
MODELO_PATH = BASE_DIR / "modelo" / "modelo_veiculos.keras"
INFRACOES_DIR = BASE_DIR / "infracoes"
LOG_CSV = BASE_DIR / "registros.csv"

# Ordem alfabética (é a ordem que o Keras usa): leve = 0, pesado = 1
CLASSES = ["leve", "pesado"]
IMG_SIZE = (224, 224)

# Câmera do notebook (0 = padrão; tente 1 se não abrir)
CAMERA_INDEX = 0

# Porta serial do Arduino. None = detecta sozinho. Ex.: "COM3" ou "/dev/ttyACM0"
PORTA_SERIAL = None
BAUD = 9600

# Limites de velocidade (cm/s) por tipo de veículo.
# Caminhões/vans costumam ter limite menor que carros leves.
LIMITES_CMS = {"leve": 50.0, "pesado": 35.0}

# Escala da miniatura (1:64 -> 64). Usada só para mostrar um km/h "equivalente".
# Para veículos reais, coloque 1.
ESCALA = 64

# Quantos frames recentes são usados na classificação (média das probabilidades)
FRAMES_PARA_MEDIA = 5
