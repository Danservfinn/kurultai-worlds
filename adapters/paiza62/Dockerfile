FROM python:3.12-slim-bookworm
WORKDIR /opt/entrant
COPY paiza/*.py owner.json ./paiza/
USER 65534:65534
ENTRYPOINT ["python","-B","-S","-m","paiza.client"]
CMD []
