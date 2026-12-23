FROM python:3.13-alpine
LABEL org.opencontainers.image.source="https://github.com/shivaswaroop40/podling" \
      org.opencontainers.image.description="Podling: an animated pet for a GitHub profile" \
      org.opencontainers.image.licenses="MIT"
COPY card.py /card.py
ENTRYPOINT ["python3", "/card.py"]
