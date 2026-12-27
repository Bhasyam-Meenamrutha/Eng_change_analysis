# Stage 1: Build static React/Vite bundle
FROM node:22-alpine AS builder

WORKDIR /app

COPY package.json package-lock.json* ./
RUN if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi

COPY . .

ARG VITE_API_BASE_URL=/api
ENV VITE_API_BASE_URL=${VITE_API_BASE_URL}

RUN npm run build

# Stage 2: Unprivileged nginx runtime on port 8080
FROM nginxinc/nginx-unprivileged:1.27-alpine

ENV NGINX_ENVSUBST_FILTER=BACKEND_ORIGIN \
    BACKEND_ORIGIN=""

COPY nginx.conf.template /etc/nginx/templates/default.conf.template
COPY --from=builder /app/dist /usr/share/nginx/html

USER root
RUN printf '#!/bin/sh\nset -e\nif [ -z "$BACKEND_ORIGIN" ]; then\n  echo "ERROR: BACKEND_ORIGIN environment variable must be set." >&2\n  exit 1\nfi\nexec /docker-entrypoint.sh "$@"\n' > /usr/local/bin/check-origin-entrypoint.sh \
    && chmod +x /usr/local/bin/check-origin-entrypoint.sh
USER nginx

EXPOSE 8080

ENTRYPOINT ["/usr/local/bin/check-origin-entrypoint.sh"]
CMD ["nginx", "-g", "daemon off;"]
