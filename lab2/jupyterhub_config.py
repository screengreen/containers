import os

c.JupyterHub.ip = "0.0.0.0"
c.JupyterHub.port = 8000

c.JupyterHub.db_url = os.environ["JUPYTERHUB_DB_URL"]
