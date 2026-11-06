FROM node:22-alpine

WORKDIR /app

COPY package.json package-lock.json ./
RUN npm ci --omit=dev

COPY server.js ./
RUN mkdir -p /app/auth_info_baileys && chown -R node:node /app

USER node
EXPOSE 5001

CMD ["npm", "start"]
