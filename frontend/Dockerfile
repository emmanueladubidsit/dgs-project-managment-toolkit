FROM node:22-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
# Next bakes the /api rewrite target in at build time, so it must be known here.
ARG API_ORIGIN=http://api:8010
ENV API_ORIGIN=$API_ORIGIN NEXT_TELEMETRY_DISABLED=1
RUN npm run build
EXPOSE 3010
CMD ["npx", "next", "start", "--hostname", "0.0.0.0", "--port", "3010"]
