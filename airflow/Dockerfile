# Image Airflow AtrackFit: Airflow 3.4 + pustaka pipeline (pandas, scipy, shapely, pyosmium) + paket atrackfit_pipa
FROM apache/airflow:3.4.0-python3.12
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir "apache-airflow==3.4.0" -r /tmp/requirements.txt \
      --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-3.12.txt"
COPY pipa /opt/atrackfit/pipa
COPY dags /opt/airflow/dags
ENV PYTHONPATH=/opt/atrackfit/pipa
