'''import psycopg2
from psycopg2.extras import RealDictCursor
from typing import List, Dict
import sys


class DatabaseManager:

    def __init__(self):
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
            print(f"Ошибка подключения: {e}")
            return False

    def ensure_database_exists(self) -> bool:
        try:
            if self.connect():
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

            print("База данных и таблица созданы")
            return True

        except Exception as e:
            print(f"Ошибка при создании БД: {e}")
            return False

    def save_products(self, products: List[Dict]) -> int:

        if not self.cursor:
            if not self.connect():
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

                self.cursor.execute(sql_query, (
                    product.get('product_name', '').strip(),
                    product.get('product_price', '').strip(),
                    product.get('product_url', '').strip(),
                    product.get('product_img', '').strip()
                ))
                saved += 1

            self.connection.commit()
            return saved

        except Exception as e:
            print(f"Ошибка сохранения: {e}")
            if self.connection:
                self.connection.rollback()
            return 0

    def search_products(self, search_text: str = "", limit: int = 100) -> List[Dict]:
        if not self.cursor:
            if not self.connect():
                return []

        try:
            if search_text:
                search_terms = self._generate_search_terms(search_text)

                print(f"Поисковые термины для '{search_text}': {search_terms}")

                upper_terms = []
                for term in search_terms:
                    if any(c.isalpha() for c in term):
                        upper_terms.append(term.upper())

                all_search_terms = search_terms + upper_terms

                conditions = []
                params = []

                for term in all_search_terms:
                    conditions.append("product_name ILIKE %s")
                    params.append(f'%{term}%')

                conditions_str = " OR ".join(conditions)

                sql_query = f"""
                SELECT * FROM products 
                WHERE ({conditions_str})
                ORDER BY 
                    CASE 
                        WHEN product_name ILIKE %s THEN 1
                        ELSE 2
                    END,
                    parsed_date DESC,
                    id DESC
                LIMIT %s
                """

                all_params = params + [f'%{search_text}%', limit]

                print(f"SQL запрос: {sql_query}")
                print(f"Параметры ({len(all_params)}): {all_params}")

                self.cursor.execute(sql_query, tuple(all_params))
            else:
                sql_query = """
                SELECT * FROM products 
                ORDER BY parsed_date DESC, id DESC 
                LIMIT %s
                """
                self.cursor.execute(sql_query, (limit,))

            results = self.cursor.fetchall()
            print(f"Найдено товаров: {len(results)}")
            return results

        except Exception as e:
            print(f"Ошибка поиска: {e}")
            import traceback
            traceback.print_exc()
            return self._simple_search(search_text, limit)

    def _generate_search_terms(self, search_text: str) -> List[str]:
        search_lower = search_text.lower().strip()

        scr_synonyms = {
            'куртка': ['jacket', 'JACKET', 'coat', 'COAT', 'куртк', 'куртки'],
            'пуховик': ['down jacket', 'DOWN JACKET', 'down', 'DOWN', 'down coat', 'пухов', 'пуховики'],
            'пальто': ['coat', 'COAT', 'overcoat', 'OVERCOAT', 'плащ', 'пальт', 'пальты'],
            'футболка': ['t-shirt', 'T-SHIRT', 'TSHIRT', 'T SHIRT', 'tee', 'TEE', 'футбол', 'футболки'],
            'кроссовки': ['sneakers', 'SNEAKERS', 'shoes', 'SHOES', 'обувь', 'sneaker', 'SNEAKER', 'кроссовк',
                          'кроссовки'],
            'кофта': ['hoodie', 'HOODIE', 'sweater', 'SWEATER', 'свитер', 'sweatshirt', 'SWEATSHIRT', 'кофт', 'кофты'],
            'худи': ['hoodie', 'HOODIE', 'худи', 'толстовка', 'толстовки'],
            'толстовка': ['hoodie', 'HOODIE', 'sweatshirt', 'SWEATSHIRT', 'толстовк', 'толстовки'],
            'свитер': ['sweater', 'SWEATER', 'jumper', 'JUMPER', 'pullover', 'PULLOVER', 'свитер', 'свитеры'],

            'scr': ['SCR', 'secret community', 'SECRET COMMUNITY'],
            'power': ['POWER', 'power'],
            'ice': ['ICE', 'ice'],
            'basket': ['BASKET', 'basket'],
            'down': ['DOWN', 'down'],

            'красный': ['red', 'RED', 'красн', 'красная', 'красное'],
            'синий': ['blue', 'BLUE', 'син', 'синяя', 'синее'],
            'зеленый': ['green', 'GREEN', 'зелен', 'зеленая', 'зеленое'],
            'черный': ['black', 'BLACK', 'черн', 'черная', 'черное'],
            'белый': ['white', 'WHITE', 'бел', 'белая', 'белое'],

            'v2': ['V2', 'v2', 'version 2', 'VERSION 2'],
            'v1': ['V1', 'v1', 'version 1', 'VERSION 1'],
        }

        search_terms = [search_lower]

        if search_text != search_lower:
            search_terms.append(search_text)

        words = search_lower.split()

        for word in words:
            if len(word) > 2:
                search_terms.append(word)

                search_terms.append(word.title())

        for word in words:
            if word in scr_synonyms:
                search_terms.extend(scr_synonyms[word])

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
        }

        for word in words:
            if word in simple_translation:
                search_terms.extend(simple_translation[word])

        unique_terms = list(set(search_terms))

        if len(unique_terms) > 15:
            print(f"⚠️ Много терминов ({len(unique_terms)}), ограничиваем до 15")
            important_terms = []

            if search_lower in unique_terms:
                important_terms.append(search_lower)
            if search_text in unique_terms and search_text != search_lower:
                important_terms.append(search_text)

            for word in words:
                if len(word) > 2 and word in unique_terms:
                    important_terms.append(word)

            for term in unique_terms:
                if term.isupper() and term not in important_terms:
                    important_terms.append(term)

            for term in unique_terms:
                if term not in important_terms and len(important_terms) < 15:
                    important_terms.append(term)

            unique_terms = important_terms

        print(f"Уникальные термины ({len(unique_terms)}): {unique_terms}")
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

            return self.cursor.fetchall()
        except Exception as e:
            print(f"Ошибка простого поиска: {e}")
            return []

    def count_products(self, search_text: str = "") -> int:

        if not self.cursor:
            if not self.connect():
                return 0

        try:
            if search_text:
                search_terms = self._generate_search_terms(search_text)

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
            return result['count'] if result else 0

        except Exception as e:
            print(f"Ошибка подсчета: {e}")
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
            return result['count'] if result else 0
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
                    sql_query = "DELETE FROM products"
                    self.cursor.execute(sql_query)
                else:
                    sql_query = "DELETE FROM products WHERE parsed_date < NOW() - INTERVAL '%s days'"
                    self.cursor.execute(sql_query, (days_old,))

                deleted = self.cursor.rowcount
                self.connection.commit()
                return deleted
            return 0

        except Exception as e:
            print(f"Ошибка удаления: {e}")
            if self.connection:
                self.connection.rollback()
            return 0

    def get_statistics(self) -> Dict:
        """Статистика базы"""
        if not self.cursor:
            if not self.connect():
                return {}

        try:
            self.cursor.execute("""
                SELECT 
                    COUNT(*) as total_products,
                    COUNT(CASE WHEN product_img IS NOT NULL AND product_img != '' THEN 1 END) as products_with_images,
                    MIN(parsed_date) as first_parsed,
                    MAX(parsed_date) as last_parsed,
                    COUNT(DISTINCT DATE(parsed_date)) as unique_days
                FROM products
            """)
            result = self.cursor.fetchone()
            return result if result else {}
        except Exception as e:
            print(f"Ошибка получения статистики: {e}")
            return {}

    def close(self):
        """Закрытие соединения"""
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()'''
import psycopg2
from psycopg2.extras import RealDictCursor
from typing import List, Dict
import sys
#from wbparse import WbRank


class DatabaseManager:
    def __init__(self):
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
            print(f"Ошибка подключения: {e}")
            return False

    def ensure_database_exists(self) -> bool:
        try:
            if self.connect():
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

            print("База данных и таблица созданы")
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

    def parse_wildberries_if_empty(self) -> int:
        if not self.is_database_empty():
            print("База не пуста, парсинг не требуется")
            return 0

        print("База пуста, запускаем парсинг Wildberries")

        try:
            goods_to_check = [
                {"sku": "401385455", "query": "джинсы женские"},
                {"sku": "499047922", "query": "джинсы женские"},
                {"sku": "311720382", "query": "джинсы женские"},
                {"sku": "500901385", "query": "новогодний декор"},
                {"sku": "185459879", "query": "новогодний декор"},
                {"sku": "113178770", "query": "новогодний декор"},
            ]

            wb_rank = WbRank(goods=goods_to_check)
            rank_results = wb_rank.parse_rank()
            print(f"Получено результатов позиций: {len(rank_results)}")

            print("WbRank парсит только позиции, а не данные товаров")
            print("Нужно добавить метод для парсинга товаров с Wildberries")

            return 0

        except Exception as e:
            print(f"Ошибка при парсинге Wildberries: {e}")
            return 0

    def search_products_with_autoparse(self, search_text: str = "", limit: int = 100) -> List[Dict]:
        if self.is_database_empty():
            print("База данных пуста. Запускаем парсинг Wildberries")
            parsed_count = self.parse_wildberries_if_empty()

            if parsed_count == 0:
                print("Не удалось получить товары с Wildberries")
                return []

        return self.search_products(search_text, limit)

    def save_products(self, products: List[Dict]) -> int:
        if not self.cursor:
            if not self.connect():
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

                self.cursor.execute(sql_query, (
                    product.get('product_name', '').strip(),
                    product.get('product_price', '').strip(),
                    product.get('product_url', '').strip(),
                    product.get('product_img', '').strip()
                ))
                saved += 1

            self.connection.commit()
            return saved

        except Exception as e:
            print(f"Ошибка сохранения: {e}")
            if self.connection:
                self.connection.rollback()
            return 0

    def search_products(self, search_text: str = "", limit: int = 100) -> List[Dict]:
        if not self.cursor:
            if not self.connect():
                return []

        try:
            if search_text:
                search_terms = self._generate_search_terms(search_text)

                print(f"Поисковые термины для '{search_text}': {search_terms}")

                upper_terms = []
                for term in search_terms:
                    if any(c.isalpha() for c in term):
                        upper_terms.append(term.upper())

                all_search_terms = search_terms + upper_terms

                conditions = []
                params = []

                for term in all_search_terms:
                    conditions.append("product_name ILIKE %s")
                    params.append(f'%{term}%')

                conditions_str = " OR ".join(conditions)

                sql_query = f"""
                SELECT * FROM products 
                WHERE ({conditions_str})
                ORDER BY 
                    CASE 
                        WHEN product_name ILIKE %s THEN 1
                        ELSE 2
                    END,
                    parsed_date DESC,
                    id DESC
                LIMIT %s
                """

                all_params = params + [f'%{search_text}%', limit]

                print(f"SQL запрос: {sql_query}")
                print(f"Параметры ({len(all_params)}): {all_params}")

                self.cursor.execute(sql_query, tuple(all_params))
            else:
                sql_query = """
                SELECT * FROM products 
                ORDER BY parsed_date DESC, id DESC 
                LIMIT %s
                """
                self.cursor.execute(sql_query, (limit,))

            results = self.cursor.fetchall()
            print(f"Найдено товаров: {len(results)}")

            if len(results) == 0 and search_text:
                print(f"По запросу '{search_text}' товаров не найдено")

            return results

        except Exception as e:
            print(f"Ошибка поиска: {e}")
            import traceback
            traceback.print_exc()
            return self._simple_search(search_text, limit)

    def _generate_search_terms(self, search_text: str) -> List[str]:
        search_lower = search_text.lower().strip()

        scr_synonyms = {
            'куртка': ['jacket', 'JACKET', 'coat', 'COAT', 'куртк', 'куртки'],
            'пуховик': ['down jacket', 'DOWN JACKET', 'down', 'DOWN', 'down coat', 'пухов', 'пуховики'],
            'пальто': ['coat', 'COAT', 'overcoat', 'OVERCOAT', 'плащ', 'пальт', 'пальты'],
            'футболка': ['t-shirt', 'T-SHIRT', 'TSHIRT', 'T SHIRT', 'tee', 'TEE', 'футбол', 'футболки'],
            'кроссовки': ['sneakers', 'SNEAKERS', 'shoes', 'SHOES', 'обувь', 'sneaker', 'SNEAKER', 'кроссовк',
                          'кроссовки'],
            'кофта': ['hoodie', 'HOODIE', 'sweater', 'SWEATER', 'свитер', 'sweatshirt', 'SWEATSHIRT', 'кофт', 'кофты'],
            'худи': ['hoodie', 'HOODIE', 'худи', 'толстовка', 'толстовки'],
            'толстовка': ['hoodie', 'HOODIE', 'sweatshirt', 'SWEATSHIRT', 'толстовк', 'толстовки'],
            'свитер': ['sweater', 'SWEATER', 'jumper', 'JUMPER', 'pullover', 'PULLOVER', 'свитер', 'свитеры'],

            'scr': ['SCR', 'secret community', 'SECRET COMMUNITY'],
            'power': ['POWER', 'power'],
            'ice': ['ICE', 'ice'],
            'basket': ['BASKET', 'basket'],
            'down': ['DOWN', 'down'],

            'красный': ['red', 'RED', 'красн', 'красная', 'красное'],
            'синий': ['blue', 'BLUE', 'син', 'синяя', 'синее'],
            'зеленый': ['green', 'GREEN', 'зелен', 'зеленая', 'зеленое'],
            'черный': ['black', 'BLACK', 'черн', 'черная', 'черное'],
            'белый': ['white', 'WHITE', 'бел', 'белая', 'белое'],

            'v2': ['V2', 'v2', 'version 2', 'VERSION 2'],
            'v1': ['V1', 'v1', 'version 1', 'VERSION 1'],
        }

        search_terms = [search_lower]

        if search_text != search_lower:
            search_terms.append(search_text)

        words = search_lower.split()

        for word in words:
            if len(word) > 2:
                search_terms.append(word)
                search_terms.append(word.title())

        for word in words:
            if word in scr_synonyms:
                search_terms.extend(scr_synonyms[word])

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
        }

        for word in words:
            if word in simple_translation:
                search_terms.extend(simple_translation[word])

        unique_terms = list(set(search_terms))

        if len(unique_terms) > 15:
            print(f"Много терминов ({len(unique_terms)}), ограничиваем до 15")
            important_terms = []

            if search_lower in unique_terms:
                important_terms.append(search_lower)
            if search_text in unique_terms and search_text != search_lower:
                important_terms.append(search_text)

            for word in words:
                if len(word) > 2 and word in unique_terms:
                    important_terms.append(word)

            for term in unique_terms:
                if term.isupper() and term not in important_terms:
                    important_terms.append(term)

            for term in unique_terms:
                if term not in important_terms and len(important_terms) < 15:
                    important_terms.append(term)

            unique_terms = important_terms

        print(f"Уникальные термины ({len(unique_terms)}): {unique_terms}")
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

            if len(results) == 0 and search_text:
                print(f"Простой поиск по '{search_text}' не дал результатов")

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
                search_terms = self._generate_search_terms(search_text)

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

            if count == 0 and search_text:
                print(f"По запросу '{search_text}' товаров не найдено (count=0)")

            return count

        except Exception as e:
            print(f"Ошибка подсчета: {e}")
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

            if count == 0 and search_text:
                print(f"Простой подсчет по '{search_text}' = 0")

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
                    sql_query = "DELETE FROM products"
                    self.cursor.execute(sql_query)
                else:
                    sql_query = "DELETE FROM products WHERE parsed_date < NOW() - INTERVAL '%s days'"
                    self.cursor.execute(sql_query, (days_old,))

                deleted = self.cursor.rowcount
                self.connection.commit()

                print(f"Удалено товаров: {deleted}")
                if deleted == 0:
                    print("Не удалено ни одного товара")

                return deleted
            return 0

        except Exception as e:
            print(f"Ошибка удаления: {e}")
            if self.connection:
                self.connection.rollback()
            return 0

    def get_statistics(self) -> Dict:
        if not self.cursor:
            if not self.connect():
                return {}

        try:
            self.cursor.execute("""
                SELECT 
                    COUNT(*) as total_products,
                    COUNT(CASE WHEN product_img IS NOT NULL AND product_img != '' THEN 1 END) as products_with_images,
                    MIN(parsed_date) as first_parsed,
                    MAX(parsed_date) as last_parsed,
                    COUNT(DISTINCT DATE(parsed_date)) as unique_days
                FROM products
            """)
            result = self.cursor.fetchone()

            if result and result['total_products'] == 0:
                print("База данных пуста (total_products = 0)")

            return result if result else {}
        except Exception as e:
            print(f"Ошибка получения статистики: {e}")
            return {}

    def close(self):
        if self.cursor:
            self.cursor.close()
        if self.connection:
            self.connection.close()