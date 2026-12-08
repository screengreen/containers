FROM jupyterhub/jupyterhub:5.2.1

RUN pip install --no-cache-dir psycopg2-binary \
 && apt-get update \
 && apt-get install -y --no-install-recommends git \
 && rm -rf /var/lib/apt/lists/* \
 && useradd -m jupyter \
 && mkdir /data \
 && chown jupyter /data

USER jupyter
WORKDIR /data
VOLUME /data
EXPOSE 8000

CMD ["jupyterhub"]