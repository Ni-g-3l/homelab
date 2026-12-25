FROM python:3.12-alpine

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY user_manager.py .
COPY static/ static/

EXPOSE 8092
USER 1000:1000

CMD ["python", "user_manager.py"]
