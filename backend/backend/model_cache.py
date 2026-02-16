from deepface import DeepFace
from dotenv import load_dotenv
import os
MODELS = {}

def load_models():
    model = os.getenv("DEEPFACE_MODEL")
    MODELS[model] = DeepFace.build_model(model)

    print("DeepFace models loaded ✅")
