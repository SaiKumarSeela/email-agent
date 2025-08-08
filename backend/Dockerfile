# Step 1: Use official Python 3.11.9 image
FROM python:3.11.9-slim

# Set working directory
WORKDIR /app

# Install dependencies
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Copy all code
COPY . /app

# expose to port 8000
EXPOSE 8002

# run fastapi
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8002"]
