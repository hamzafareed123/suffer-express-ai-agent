FROM node:22-alpine AS deps

WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:22-alpine AS builder

WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .

ARG NEXT_PUBLIC_API_URL
ARG NEXT_PUBLIC_COMPANY_WHATSAPP
ARG API_PROXY_TARGET
ARG NEXT_OUTPUT_STANDALONE=true
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
ENV NEXT_PUBLIC_COMPANY_WHATSAPP=${NEXT_PUBLIC_COMPANY_WHATSAPP}
ENV API_PROXY_TARGET=${API_PROXY_TARGET}
ENV NEXT_OUTPUT_STANDALONE=${NEXT_OUTPUT_STANDALONE}

RUN if [ -z "$NEXT_PUBLIC_API_URL" ] || [ -z "$API_PROXY_TARGET" ]; then \
      echo "NEXT_PUBLIC_API_URL and API_PROXY_TARGET are required at build time" >&2; \
      exit 1; \
    fi && npm run build

FROM node:22-alpine AS runner

WORKDIR /app
ENV NODE_ENV=production
ENV PORT=8080
ENV HOSTNAME=0.0.0.0

RUN addgroup --system --gid 1001 nodejs \
    && adduser --system --uid 1001 nextjs

COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static

USER nextjs
EXPOSE 8080
CMD ["node", "server.js"]
