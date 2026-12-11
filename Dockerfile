FROM python:3.15-trixie

WORKDIR /docs
COPY . /docs/

RUN pip install --no-cache-dir -r requirements.txt

# extensions/recipes.py is imported from the repo root
ENV PYTHONPATH=.
CMD ["zensical", "serve", "-a", "0.0.0.0:8181"]
