FROM node:22-bookworm-slim
RUN apt-get update && apt-get install -y --no-install-recommends python3 && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY web-app/package*.json ./web-app/
RUN cd web-app && npm ci
COPY . .
RUN npm --prefix web-app run build
USER node
ENV PMA_HOST=0.0.0.0
CMD ["node", "web-app/server.js"]
