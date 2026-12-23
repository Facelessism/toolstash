
FROM node:22-bookworm-slim

WORKDIR /app

# Install Python alongside Node.js
RUN apt-get update \
    && apt-get install -y --no-install-recommends python3 \
    && rm -rf /var/lib/apt/lists/*

# Install production Node.js dependencies
COPY package.json package-lock.json ./
RUN npm ci --omit=dev

# Copy the application
COPY . .

# Start the Python backend
CMD ["python3", "server.py"]

