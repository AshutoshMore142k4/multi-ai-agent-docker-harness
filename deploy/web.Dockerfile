FROM node:22-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY frontend ./frontend
ARG VITE_API_URL=http://localhost:8000
RUN npm run build:web

FROM nginx:1.29-alpine
COPY --from=build /app/dist /usr/share/nginx/html
