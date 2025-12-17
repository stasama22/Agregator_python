import asyncio
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import List, Dict
import sys
from parser import Parser


class DatabaseManager:
    def __init__(self):
        self.parser = Parser()
        self.connection = None
        self.cursor = None
        self.config = {
            'host': 'localhost',
            'port': 5433,
            'user': 'postgres',
            'password': '12345678',
            'database': 'products_db1'
        }

    def connect(self) -> bool:
        try:
            self.connection = psycopg2.connect(**self.config)
            self.cursor = self.connection.cursor(cursor_factory=RealDictCursor)
            return True
        except Exception as e:
            print(f"Ошибка подключения к БД {self.config['database']}: {e}")
            return False

    def ensure_database_exists(self) -> bool:
        try:
            if self.connect():
                print(f"База данных {self.config['database']} уже существует")
                return True

            sys_conn = psycopg2.connect(
                host=self.config['host'],
                port=self.config['port'],
                user=self.config['user'],
                password=self.config['password'],
                database='postgres'
            )
            sys_conn.autocommit = True
            sys_cursor = sys_conn.cursor()

            sys_cursor.execute(f"CREATE DATABASE {self.config['database']}")

            sys_cursor.close()
            sys_conn.close()

            if not self.connect():
                print("Не удалось подключиться к созданной базе данных")
                return False

            create_table = """
            CREATE TABLE IF NOT EXISTS products (
                id SERIAL PRIMARY KEY,
                product_name VARCHAR(500),
                product_price VARCHAR(100),
                product_url VARCHAR(1000) UNIQUE,
                product_img TEXT,
                parsed_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
            """
            self.cursor.execute(create_table)
            self.connection.commit()

            self.cursor.execute("""
                CREATE INDEX IF NOT EXISTS idx_product_name 
                ON products USING gin(to_tsvector('russian', product_name))
            """)
            self.connection.commit()

            return True

        except Exception as e:
            print(f"Ошибка при создании БД: {e}")
            return False

    def is_database_empty(self) -> bool:
        try:
            if not self.cursor:
                if not self.connect():
                    return True

            self.cursor.execute("SELECT COUNT(*) as count FROM products")
            result = self.cursor.fetchone()
            count = result['count'] if result else 0
            return count == 0
        except Exception as e:
            print(f"Ошибка проверки базы: {e}")
            return True

    def save_products(self, products: List[Dict]) -> int:
        if not self.cursor:
            if not self.connect():
                return 0

        if not products:
            return 0

        saved = 0
        try:
            for product in products:
                if not product.get('product_url'):
                    continue

                sql_query = """
                INSERT INTO products (product_name, product_price, product_url, product_img) 
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (product_url) 
                DO UPDATE SET 
                    product_name = EXCLUDED.product_name,
                    product_price = EXCLUDED.product_price,
                    product_img = EXCLUDED.product_img,
                    parsed_date = CURRENT_TIMESTAMP
                """

                try:
                    self.cursor.execute(sql_query, (
                        product.get('product_name', '').strip()[:500],
                        product.get('product_price', '').strip()[:100],
                        product.get('product_url', '').strip()[:1000],
                        product.get('product_img', '').strip()
                    ))
                    saved += 1
                except Exception as e:
                    print(f"Ошибка сохранения товара {product.get('product_url')}: {e}")
                    continue

            self.connection.commit()
            return saved

        except Exception as e:
            print(f"Ошибка сохранения товаров: {e}")
            if self.connection:
                self.connection.rollback()
            return 0

    def search_products(self, search_text: str = "", limit: int = 100) -> List[Dict]:
        if not self.cursor:
            if not self.connect():
                return []
        try:

            results = self.search_products_db(search_text, limit)

            if len(results) < 10 and search_text:
                parsed_products = self._run_async_parsing(search_text)

                if parsed_products:
                    saved = self.save_products(parsed_products)
                    results = self.search_products_db(search_text, limit)

            return results

        except Exception as e:
            print(f"Ошибка при поиске товаров: {e}")
            import traceback
            traceback.print_exc()
            return []

    def _run_async_parsing(self, search_text: str = "") -> List[Dict]:
        try:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                parsed_products = loop.run_until_complete(
                    self.parser.parse_on_nothing(search_text)
                )
                return parsed_products
            except Exception as e:
                print(f"Ошибка при выполнении парсинга: {e}")
                return []
            finally:
                loop.close()

        except Exception as e:
            print(f"Ошибка при создании event loop: {e}")
            return []

    def search_products_db(self, search_text: str = "", limit: int = 100) -> List[Dict]:

        if not self.cursor:
            if not self.connect():
                return []

        try:
            if search_text:

                search_terms = self._generate_words_for_search(search_text)
                conditions = []
                params = []

                for term in search_terms:
                    conditions.append("product_name ILIKE %s")
                    params.append(f'%{term}%')

                conditions_str = " OR ".join(conditions)

                sql_query = f"""
                SELECT * FROM products 
                WHERE ({conditions_str})
                ORDER BY 
                    CASE 
                        WHEN product_name ILIKE %s THEN 1
                        WHEN product_name ILIKE %s THEN 2
                        ELSE 3
                    END,
                    parsed_date DESC,
                    id DESC
                LIMIT %s
                """

                all_params = params + [f'%{search_text}%', f'%{search_text.lower()}%', limit]

                self.cursor.execute(sql_query, tuple(all_params))

            else:
                sql_query = """
                SELECT * FROM products 
                ORDER BY parsed_date DESC, id DESC 
                LIMIT %s
                """
                self.cursor.execute(sql_query, (limit,))

            results = self.cursor.fetchall()
            return results

        except Exception as e:
            print(f"Ошибка поиска в базе данных: {e}")
            return self._simple_search(search_text, limit)

    def _generate_words_for_search(self, search_text: str) -> List[str]:
        if not search_text:
            return []

        search_lower = search_text.lower().strip()
        search_terms = set()

        search_terms.add(search_lower)
        if search_text != search_lower:
            search_terms.add(search_text)

        words = search_lower.split()
        for word in words:
            if len(word) > 2:
                search_terms.add(word)
                search_terms.add(word.title())
                search_terms.add(word.upper())

        try:
            from parser import scr_synonyms

            for word in words:
                if word in scr_synonyms:
                    for synonym in scr_synonyms[word]:
                        search_terms.add(synonym.lower())
                        search_terms.add(synonym.upper())
        except ImportError:
            print("Не удалось импортировать синонимы из парсера")

        simple_translation = {
            'куртка': ['jacket', 'JACKET', 'coat', 'COAT'],
            'пуховик': ['down jacket', 'DOWN JACKET'],
            'пальто': ['coat', 'COAT'],
            'футболка': ['t-shirt', 'T-SHIRT'],
            'кроссовки': ['sneakers', 'SNEAKERS'],
            'кофта': ['hoodie', 'HOODIE'],
            'худи': ['hoodie', 'HOODIE'],
            'толстовка': ['hoodie', 'HOODIE'],
            'свитер': ['sweater', 'SWEATER'],
            'красный': ['red', 'RED'],
            'синий': ['blue', 'BLUE'],
            'зеленый': ['green', 'GREEN'],
            'черный': ['black', 'BLACK'],
            'белый': ['white', 'WHITE'],
            'бомбер': ['bomber', 'BOMBER', 'BOMBER JACKET']
        }

        for word in words:
            if word in simple_translation:
                for translation in simple_translation[word]:
                    search_terms.add(translation.lower())
                    search_terms.add(translation.upper())

        unique_terms = list(search_terms)

        if len(unique_terms) > 20:

            prioritized_terms = []

            if search_lower in unique_terms:
                prioritized_terms.append(search_lower)
            if search_text in unique_terms and search_text != search_lower:
                prioritized_terms.append(search_text)

            for word in words:
                if word in unique_terms and word not in prioritized_terms:
                    prioritized_terms.append(word)

            for term in unique_terms:
                if term not in prioritized_terms and len(prioritized_terms) < 20:
                    prioritized_terms.append(term)

            unique_terms = prioritized_terms

        return unique_terms

    def _simple_search(self, search_text: str = "", limit: int = 100) -> List[Dict]:
        try:
            if search_text:
                sql_query = """
                SELECT * FROM products 
                WHERE product_name ILIKE %s 
                ORDER BY parsed_date DESC, id DESC
                LIMIT %s
                """
                self.cursor.execute(sql_query, (f'%{search_text}%', limit))
            else:
                sql_query = """
                SELECT * FROM products 
                ORDER BY parsed_date DESC, id DESC 
                LIMIT %s
                """
                self.cursor.execute(sql_query, (limit,))

            results = self.cursor.fetchall()
            return results

        except Exception as e:
            print(f"Ошибка простого поиска: {e}")
            return []

    def count_products(self, search_text: str = "") -> int:
        if not self.cursor:
            if not self.connect():
                return 0

        try:
            if search_text:
                search_terms = self._generate_words_for_search(search_text)

                conditions = []
                params = []

                for term in search_terms:
                    conditions.append("product_name ILIKE %s")
                    params.append(f'%{term}%')

                conditions_str = " OR ".join(conditions)

                sql_query = f"""
                SELECT COUNT(*) as count 
                FROM products 
                WHERE ({conditions_str})
                """
                self.cursor.execute(sql_query, tuple(params))
            else:
                sql_query = "SELECT COUNT(*) as count FROM products"
                self.cursor.execute(sql_query)

            result = self.cursor.fetchone()
            count = result['count'] if result else 0
            return count

        except Exception as e:
            print(f"Ошибка подсчета товаров: {e}")
            return self._simple_count(search_text)

    def _simple_count(self, search_text: str = "") -> int:
        try:
            if search_text:
                sql_query = """
                SELECT COUNT(*) as count 
                FROM products 
                WHERE product_name ILIKE %s
                """
                self.cursor.execute(sql_query, (f'%{search_text}%',))
            else:
                sql_query = "SELECT COUNT(*) as count FROM products"
                self.cursor.execute(sql_query)

            result = self.cursor.fetchone()
            count = result['count'] if result else 0
            return count

        except Exception as e:
            print(f"Ошибка простого подсчета: {e}")
            return 0

    def delete_products(self, days_old: int = None) -> int:
        if not self.cursor:
            if not self.connect():
                return 0

        try:
            if days_old is not None:
                if days_old == 0:
                    self.cursor.execute("SELECT COUNT(*) as count FROM products")
                    total_before = self.cursor.fetchone()['count']

                    sql_query = "DELETE FROM products"
                    self.cursor.execute(sql_query)

                    self.connection.commit()

                    self.cursor.execute("SELECT COUNT(*) as count FROM products")
                    total_after = self.cursor.fetchone()['count']

                    deleted = total_before - total_after
                    return deleted
                else:
                    sql_query = """
                    DELETE FROM products 
                    WHERE parsed_date < NOW() - INTERVAL '%s days'
                    """
                    self.cursor.execute(sql_query, (days_old,))

                    deleted = self.cursor.rowcount
                    self.connection.commit()

                    return deleted
            return 0

        except Exception as e:
            print(f"Ошибка удаления товаров: {e}")
            if self.connection:
                self.connection.rollback()
            return 0

    def get_recent_products(self, limit: int = 30) -> List[Dict]:
        if not self.cursor:
            if not self.connect():
                return []

        try:
            sql_query = """
            SELECT * FROM products 
            ORDER BY parsed_date DESC, id DESC 
            LIMIT %s
            """
            self.cursor.execute(sql_query, (limit,))
            return self.cursor.fetchall()
        except Exception as e:
            print(f"Ошибка получения последних товаров: {e}")
            return []

    def close(self):
        try:
            if self.cursor:
                self.cursor.close()

            if self.connection:
                self.connection.close()
        except Exception as e:
            print(f"Ошибка при закрытии соединения: {e}")

    def __del__(self):
        self.close()