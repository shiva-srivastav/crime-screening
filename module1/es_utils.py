# es_utils.py

from elasticsearch import Elasticsearch

# ES is running locally without security (Module 4 simple dev mode)
ES_HOST = "http://localhost:9200"


def get_es_client():
    """
    Create and return an Elasticsearch client.
    """
    return Elasticsearch(ES_HOST)
