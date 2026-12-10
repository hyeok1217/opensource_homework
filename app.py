import io, os, urllib.request
from fastapi import FastAPI, File, UploadFile, Request
from fastapi.templating import Jinja2Templates
from PIL import Image
import torch
from torchvision import models

DEPLOY_VERSION = os.getenv("DEPLOY_VERSION", "local")
MODEL_NAME = "MobileNetV3-Small"
app = FastAPI()
templates = Jinja2Templates(directory="templates")

weights = models.MobileNet_V3_Small_Weights.DEFAULT
model = models.mobilenet_v3_small(weights=weights)
model.eval()
preprocess = weights.transforms()

if os.path.exists("/app/imagenet_classes.txt"):
    with open("/app/imagenet_classes.txt", "r", encoding="utf-8") as f:
        classes = [line.strip() for line in f]
else:
    url = "https://raw.githubusercontent.com/pytorch/hub/master/imagenet_classes.txt"
    classes = [line.decode("utf-8").strip() for line in urllib.request.urlopen(url)]

@app.get("/")
def read_root(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.get("/health")
def health():
    return {"status": "ok", "version": DEPLOY_VERSION, "model": MODEL_NAME}

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    image_data = await file.read()
    image = Image.open(io.BytesIO(image_data)).convert("RGB")
    input_tensor = preprocess(image).unsqueeze(0)
    with torch.no_grad():
        output = model(input_tensor)
        probs = torch.nn.functional.softmax(output[0], dim=0)
        top_prob, top_catid = torch.topk(probs, 1)
    confidence = top_prob[0].item() * 100
    return {
        "version": DEPLOY_VERSION,
        "model": MODEL_NAME,
        "breed": classes[top_catid[0]],
        "confidence": f"{confidence:.2f}%",
        "needs_retraining": confidence < 60.0,
    }
