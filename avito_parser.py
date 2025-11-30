import random

from playwright.async_api import async_playwright
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup


class Parser:
    def __init__(self):
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        ]

    def choose_rand(self):
        return random.choice(self.user_agents)

    async def parse_with_playwright(self, url="https://scrmerch.ru/outerclothing"):
        print(f"Начинаем парсинг страницы: {url}")

        async with async_playwright() as p:
            # Запускаем браузер
            browser = await p.chromium.launch(headless=True)
            context = browser.new_context(user_agent=self.choose_rand())
            page = context.new_page()

            try:
                print("Переходим на страницу...")
                # Переходим на страницу и ждем загрузки сети
                page.goto(url, wait_until='networkidle')

                print("Ожидаем загрузки контейнера с товарами...")
                # Ждем загрузки контента
                page.wait_for_selector('.js-store-grid-cont')

                print("Прокручиваем страницу для загрузки всех товаров...")
                # Прокручиваем страницу для загрузки всех товаров
                self.scroll_page(page)

                # Даем время на завершение загрузки
                page.wait_for_timeout(2000)

                print("Получаем HTML содержимое...")
                # Получаем HTML после полной загрузки
                html = page.content()
                soup = BeautifulSoup(html, 'lxml')

                products = self.extract_products(soup)
                print(f"\n=== ПАРСИНГ ЗАВЕРШЕН ===")
                print(f"Всего найдено товаров: {len(products)}")

                return products

            except Exception as e:
                print(f"Ошибка при парсинге: {e}")
                # В случае ошибки пробуем получить хотя бы то, что загрузилось
                try:
                    html = page.content()
                    soup = BeautifulSoup(html, 'lxml')
                    return self.extract_products(soup)
                except:
                    return []
            finally:
                browser.close()

    def scroll_page(self, page, scroll_pause_time=1):
        """Прокручивает страницу до конца"""
        last_height = page.evaluate("document.body.scrollHeight")
        scroll_attempts = 0
        max_attempts = 10

        while scroll_attempts < max_attempts:
            # Прокручиваем вниз
            page.evaluate("window.scrollTo(0, document.body.scrollHeight);")

            # Ждем загрузки
            page.wait_for_timeout(scroll_pause_time * 1000)

            # Проверяем новую высоту
            new_height = page.evaluate("document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height
            scroll_attempts += 1

        print(f"Прокручено {scroll_attempts} раз")

    def extract_products(self, soup):
        """Извлекает данные о товарах"""
        container = soup.find('div', class_='js-store-grid-cont')
        if not container:
            print("Контейнер с товарами не найден")
            return []

        # Ищем все элементы с js-product в классе
        product_cards = soup.find_all(class_=lambda x: x and 'js-product t-store__card t-store__stretch-col t-store__stretch-col_25 t-align_left t-item' in x)
        print(f"Найдено товарных карточек: {len(product_cards)}")

        # Альтернативный поиск, если основной не сработал
        if len(product_cards) == 0:
            product_cards = container.find_all('div', class_=lambda x: x and 'product' in x.lower())
            print(f"Альтернативный поиск: {len(product_cards)} карточек")

        products = []
        for i, product in enumerate(product_cards):
            product_data = self.extract_product_data(product, i)
            if product_data:
                products.append(product_data)

        return products

    def extract_product_data(self, product, index):
        """Извлекает данные одного товара"""
        # Получаем URL
        data_url = product.get('data-product-url')
        link_tag = product.find('a', href=True)
        href_url = link_tag['href'] if link_tag else None
        final_url = data_url or href_url

        # Получаем название
        name = self.get_product_name(product)

        # Получаем цену
        price = self.get_product_price(product)

        # Пропускаем товары без основных данных
        if not name or name == "Название не найдено":
            return None

        return {
            'index': index + 1,
            'name': name,
            'price': price,
            'url': final_url,
            'full_url': f"https://scrmerch.ru{final_url}" if final_url and final_url.startswith('/') else final_url
        }

    def get_product_name(self, product):
        """Извлекает название товара"""
        name_elem = (product.find(class_='js-product-name') or
                     product.find(class_='product-name') or
                     product.find('h3') or
                     product.find('h4') or
                     product.find('h2') or
                     product.find(class_=lambda x: x and 'name' in x.lower()))
        return name_elem.get_text(strip=True) if name_elem else "Название не найдено"

    def get_product_price(self, product):
        """Извлекает цену товара"""
        price_elem = (product.find(class_='js-product-price') or
                      product.find(class_='product-price') or
                      product.find(class_='price') or
                      product.find(class_=lambda x: x and 'price' in x.lower()))
        return price_elem.get_text(strip=True) if price_elem else "Цена не найдена"

    def print_all_products(self, products):
        """Выводит информацию о всех товарах"""
        if not products:
            print("Нет данных о товарах для отображения")
            return

        print(f"\n{'=' * 50}")
        print(f"НАЙДЕНО ТОВАРОВ: {len(products)}")
        print(f"{'=' * 50}")

        for product in products:
            self.print_product_info(product)

    def print_product_info(self, product_data):
        """Выводит информацию о товаре"""
        print(f"\n--- Товар {product_data['index']} ---")
        print(f"📦 Название: {product_data['name']}")
        print(f"💰 Цена: {product_data['price']}")
        print(f"🔗 URL: {product_data['url']}")
        if product_data['full_url'] and product_data['full_url'] != product_data['url']:
            print(f"🌐 Полный URL: {product_data['full_url']}")
        print(f"{'-' * 30}")

    def save_to_file(self, products, filename="products.txt"):
        """Сохраняет результаты в файл"""
        try:
            with open(filename, 'w', encoding='utf-8') as f:
                f.write(f"Результаты парсинга: {len(products)} товаров\n")
                f.write("=" * 50 + "\n")

                for product in products:
                    f.write(f"\nТовар {product['index']}:\n")
                    f.write(f"Название: {product['name']}\n")
                    f.write(f"Цена: {product['price']}\n")
                    f.write(f"URL: {product['url']}\n")
                    if product['full_url'] and product['full_url'] != product['url']:
                        f.write(f"Полный URL: {product['full_url']}\n")
                    f.write("-" * 30 + "\n")

            print(f"\n✅ Результаты сохранены в файл: {filename}")
        except Exception as e:
            print(f"❌ Ошибка при сохранении в файл: {e}")


def main():
    """Основная функция"""
    print("🚀 Запуск парсера динамических страниц")
    print("=" * 50)

    # Создаем экземпляр парсера
    parser = Parser()

    # Запускаем парсинг
    products = parser.parse_with_playwright()

    # Выводим результаты
    if products:
        parser.print_all_products(products)

        # Сохраняем в файл
        parser.save_to_file(products)

        # Дополнительная статистика
        print(f"\n📊 СТАТИСТИКА:")
        print(f"Успешно спарсено: {len(products)} товаров")

        # Товары с ценами
        priced_products = [p for p in products if p['price'] != "Цена не найдена"]
        print(f"Товаров с ценами: {len(priced_products)}")

        # Товары с полными URL
        full_url_products = [p for p in products if p['full_url']]
        print(f"Товаров с полными URL: {len(full_url_products)}")

    else:
        print("❌ Не удалось найти товары. Возможные причины:")
        print("   - Сайт изменил структуру")
        print("   - Проблемы с подключением")
        print("   - Требуется обновление селекторов")
        print("   - Динамический контент не загрузился")

    print("\n🎯 Парсинг завершен!")


if __name__ == "__main__":
    main()
