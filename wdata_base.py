import time
from urllib.parse import unquote, urlparse, parse_qs, urlencode, urlunparse
from datetime import datetime, timedelta
import supabase
from loguru import logger
from pydantic import ValidationError
from requests.cookies import RequestsCookieJar
import psycopg2
from dotenv import load_dotenv
import os
import mysql.connector

# поменять так плохо хранить переменные
'''class PrintInDB:
    def __init__(self):
        load_dotenv()
        self.config = {
            'user': os.getenv('USER'),
            'password': os.getenv('PASSWORD'),
            'host': os.getenv('HOST'),
            'port': os.getenv('PORT'),
            'database': os.getenv('DATABASE')
        }
        self.connection = None
        self.cursor = None
    def connect(self):
        try:
            if self.connection is None or self.connection.closed:
                self.connection = psycopg2.connect(**self.config)
                cursor = self.connection.cursor()
                print("successfully connected to database")
        except (Exception, psycopg2.Error) as error:
            logger.error(error)
    def disconnect(self):
        if not(self.connection is None or self.connection.closed):
            self.connection.close()
    def create_table(self, table):

    def add_'''

class PrintInDB:
    def __init__(self):
        load_dotenv()
        self.config = {
            'user': os.getenv('USER'),
            'password': os.getenv('PASSWORD'),
            'host': os.getenv('HOST'),
            'database': os.getenv('DATABASE')
        }
        self.connection = None
        self.cursor = None
    def connect(self):
        try:
            if self.connection is None or self.connection.closed:
                self.connection = psycopg2.connect(**self.config)
                cursor = self.connection.cursor()
                print("successfully connected to database")
        except (Exception, psycopg2.Error) as error:
            logger.error(error)
    def disconnect(self):
        if not(self.connection is None or self.connection.closed):
            self.connection.close()
    def create_table(self, table):

    def add_




