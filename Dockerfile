FROM node:22-alpine
ENV NODE_ENV=production PORT=3000 DATA_DIR=/data
WORKDIR /app
# bundle.tar.gz holds server/ and public/; ADD unpacks local tar archives
ADD bundle.tar.gz /app/
# Ward Kelabu ships in its own archives (each under 4 MB)
ADD ward-kelabu-1.tar.gz ward-kelabu-2.tar.gz ward-kelabu-3.tar.gz /app/
# Rumah Api
ADD rumah-api.tar.gz /app/
# Nyamuk and Lalat (3D mosquito and fly games)
ADD nyamuk.tar.gz lalat.tar.gz /app/
# Void Deck FC (3D void deck football)
ADD voiddeck.tar.gz /app/
# Kucing Kampung (3D kampung cat adventure)
ADD kucing.tar.gz /app/
# Two Medics (3D EMT airway, IV and IO trainer)
ADD two-medics.tar.gz /app/
RUN mkdir -p /data && chown -R node:node /data
USER node
EXPOSE 3000
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD wget -qO- http://127.0.0.1:3000/healthz || exit 1
CMD ["node", "server/server.js"]
