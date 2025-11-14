FROM python:3.11-slim
WORKDIR /app
COPY . .
RUN pip install --no-cache-dir -r requirements.txt --trusted-host=pypi.org --trusted-host=files.pythonhosted.org
EXPOSE 5000
CMD ["python", "app.py"]
