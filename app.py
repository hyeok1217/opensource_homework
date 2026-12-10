import io
import urllib.request
from fastapi import FastAPI, File, UploadFile, Request
from fastapi.templating import Jinja2Templates
from PIL import Image
import torch
from torchvision import models

APP_VERSION = "v2.0"

app = FastAPI()
templates = Jinja2Templates(directory="templates")

weights = models.MobileNet_V3_Small_Weights.DEFAULT
model = models.mobilenet_v3_small(weights=weights)
model.eval()
preprocess = weights.transforms()

url = "https://raw.githubusercontent.com/pytorch/hub/master/imagenet_classes.txt"
classes = [line.strip() for line in urllib.request.urlopen(url)]

@app.get("/")
def read_root(request: Request):
    return templates.TemplateResponse(request=request, name="index.html")

@app.post("/predict")
async def predict(file: UploadFile = File(...)):
    image_data = await file.read()
    image = Image.open(io.BytesIO(image_data)).convert("RGB")

    input_tensor = preprocess(image).unsqueeze(0)
    with torch.no_grad():
        output = model(input_tensor)
        probabilities = torch.nn.functional.softmax(output[0], dim=0)
        top_prob, top_catid = torch.topk(probabilities, 1)

    predicted_breed = classes[top_catid[0]]
    confidence = top_prob[0].item() * 100
    needs_retraining = confidence < 60.0

    return {
        "version": APP_VERSION,
        "breed": predicted_breed,
        "confidence": f"{confidence:.2f}%",
        "needs_retraining": needs_retraining
    }
