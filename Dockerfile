# TV&Chill für den Homeserver. Am einfachsten mit: docker compose up -d
FROM python:3.13-alpine
LABEL org.opencontainers.image.source=https://github.com/tobiimaaan/tvandchill
LABEL org.opencontainers.image.description="TV&Chill für zu Hause: digitale TV-Zeitung (EPG) für alle deutschen Sender"
RUN apk add --no-cache tzdata && adduser -D -u 1000 tv && mkdir /daten && chown tv /daten
WORKDIR /app
COPY sender.json ./
COPY werkzeug werkzeug
COPY seite seite
COPY logos logos
COPY zuhause/tvandchill.py zuhause/
ENV TVCHILL_DOCKER=1 TVCHILL_DATEN=/daten TZ=Europe/Berlin PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER tv
VOLUME /daten
EXPOSE 8787
HEALTHCHECK --interval=60s --timeout=10s --start-period=30s CMD ["python3", "zuhause/tvandchill.py", "--lage"]
CMD ["python3", "zuhause/tvandchill.py", "--dienst"]
