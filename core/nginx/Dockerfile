# nginx container of SAGE Core (SDD 2.2): serves the web interface (M1) and
# forwards /api and /agent to core-api. Build context: repository root.

# Stage 1: build the web interface
FROM node:24-alpine AS web-ui
WORKDIR /web-ui
COPY web-ui/package.json web-ui/package-lock.json ./
RUN npm ci
COPY web-ui/ ./
RUN npm run build

# Stage 2: nginx with the built files
FROM nginx:1.28-alpine
COPY core/nginx/nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=web-ui /web-ui/dist /usr/share/nginx/html
EXPOSE 80
