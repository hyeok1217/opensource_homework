FROM python:3.12-slim
WORKDIR /app
RUN apt-get update && apt-get install -y libgl1 libglib2.0-0 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt
RUN python -c "import urllib.request; from torchvision import models; urllib.request.urlretrieve('https://raw.githubusercontent.com/pytorch/hub/master/imagenet_classes.txt', '/app/imagenet_classes.txt'); models.mobilenet_v3_small(weights=models.MobileNet_V3_Small_Weights.DEFAULT); models.mobilenet_v3_large(weights=models.MobileNet_V3_Large_Weights.DEFAULT)"
COPY . .
EXPOSE 8000
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
