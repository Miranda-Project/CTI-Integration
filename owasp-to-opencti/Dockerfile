FROM python:3.10-slim

WORKDIR /app
COPY . /app

RUN apt-get update &&     apt-get install -y libmagic1 &&     pip install --no-cache-dir -r requirements.txt

ENTRYPOINT ["python", "connector.py"]
