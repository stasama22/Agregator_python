import asyncio
import random
from urllib.parse import urljoin
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from typing import List, Dict

furls = {
    'https://foreverforeign.by/',
    'https://scrmerch.ru/',
    'https://emptymirrors.com/',
    'https://automaticvertical.ru/?utm_source=tg',
    'https://www.selfharm.online/',
    'https://phrari.ru/',
    'https://www.michaelmess.store/',
    'https://dieyoung.ru/',
    'https://fusionoff.ru/'
}

scr_synonyms = {
    'куртка': ['jacket', 'JACKET', 'coat', 'COAT', 'куртк', 'куртки'],
    'пуховик': ['down jacket', 'DOWN JACKET', 'down', 'DOWN', 'down coat', 'пухов', 'пуховики'],
    'пальто': ['coat', 'COAT', 'overcoat', 'OVERCOAT', 'плащ', 'пальт', 'пальты'],
    'футболка': ['t-shirt', 'T-SHIRT', 'TSHIRT', 'T SHIRT', 'tee', 'TEE', 'футбол', 'футболки'],
    'кроссовки': ['sneakers', 'SNEAKERS', 'shoes', 'SHOES', 'обувь', 'sneaker', 'SNEAKER', 'кроссовк', 'кроссовки'],
    'кофта': ['hoodie', 'HOODIE', 'sweater', 'SWEATER', 'свитер', 'sweatshirt', 'SWEATSHIRT', 'кофт', 'кофты'],
    'худи': ['hoodie', 'HOODIE', 'худи', 'толстовка', 'толстовки'],
    'толстовка': ['hoodie', 'HOODIE', 'sweatshirt', 'SWEATSHIRT', 'толстовк', 'толстовки'],
    'свитер': ['sweater', 'SWEATER', 'jumper', 'JUMPER', 'pullover', 'PULLOVER', 'свитер', 'свитеры'],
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
    'bomber': ['бомбер', 'БОМБЕР', 'bomber jacket', 'BOMBER JACKET']
}


class Parser:
    def __init__(self):
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
        ]

    def get_random_user_agent(self):
        return random.choice(self.user_agents)

    async def scroll_page(self, page):
        for _ in range(3):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(0.3)

    async def parse_page(self, page, url) -> List[Dict]:
        try:
            try:
                await page.wait_for_selector('.js-store-grid-cont', timeout=3000)
            except:
                print(f"Контейнер не найден на {url}, продолжаем...")

            await self.scroll_page(page)
            content = await page.content()
            soup = BeautifulSoup(content, 'lxml')
            products = self.extract_products(url, soup)
            return products

        except Exception as e:
            print(f"Ошибка при парсинге {url}: {e}")
            return []

    def extract_products(self, base_url, soup: BeautifulSoup) -> List[Dict]:
        products = []
        container = soup.find('div', class_='js-store-grid-cont')

        if not container:
            return products

        product_cards = container.find_all(class_=lambda x: x and 'js-product' in x)

        for card in product_cards:
            try:
                name_elem = card.find(class_='js-store-prod-name')
                if not name_elem:
                    continue

                price_elem = card.find(class_='js-product-price')
                if not price_elem:
                    continue

                product_url = card.get('data-product-url', '')
                if not product_url:
                    continue

                img = card.find(class_='js-product-img')
                product_img = None
                if img:
                    product_img = img.get('data-original')

                if product_url and not product_url.startswith('http'):
                    product_url = urljoin(base_url, product_url)

                products.append({
                    'product_name': name_elem.text.strip(),
                    'product_price': price_elem.text.strip(),
                    'product_url': product_url,
                    'product_img': product_img
                })

            except Exception as e:
                continue

        return products

    async def find_category_links(self, page, base_url: str) -> List[str]:
        category_links = set()
        try:
            selectors = [
                'nav a', '.menu a', '.categories a', '.nav a',
                '[class*="category"] a', '[class*="collection"] a',
                'a[href*="category"]', 'a[href*="collection"]', 'a[href*="catalog"]'
            ]

            for selector in selectors:
                try:
                    elements = await page.query_selector_all(selector)
                    for element in elements:
                        href = await element.get_attribute('href')
                        if href:
                            full_url = urljoin(base_url, href)
                            if full_url != base_url and full_url != base_url.rstrip('/') + '/':
                                category_links.add(full_url)
                except:
                    continue

        except Exception as e:
            print(f"Ошибка поиска категорий: {e}")

        return list(category_links)

    async def parse_site_main(self, base_url: str) -> List[Dict]:
        products = []
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True)
                context = await browser.new_context(user_agent=self.get_random_user_agent())
                page = await context.new_page()

                await page.goto(base_url, wait_until='domcontentloaded', timeout=10000)

                main_products = await self.parse_page(page, base_url)
                products.extend(main_products)

                category_links = await self.find_category_links(page, base_url)
                for category_url in category_links[:3]:
                    try:
                        await page.goto(category_url, wait_until='domcontentloaded', timeout=8000)
                        category_products = await self.parse_page(page, category_url)
                        products.extend(category_products)
                    except Exception as e:
                        continue

                await browser.close()

        except Exception as e:
            print(f"Ошибка парсинга сайта {base_url}: {e}")

        return products

    async def parse_on_nothing(self, search_text: str = "") -> List[Dict]:
        prod = []

        search_keywords = self._get_search_keywords(search_text) if search_text else []

        for url in furls:
            if(len(prod) >= 10):
                break
            try:
                products = await self.parse_site_main(url)

                if search_keywords:
                    filtered_products = self._filter_products(products, search_keywords)
                    prod.extend(filtered_products)
                else:
                    prod.extend(products)

            except Exception as e:
                print(f"Ошибка при парсинге {url}: {e}")
                continue

        return prod

    def _get_search_keywords(self, search_text: str) -> List[str]:
        search_lower = search_text.lower()
        keywords = [search_lower]

        words = search_lower.split()
        keywords.extend(words)

        for word in words:
            if word in scr_synonyms:
                keywords.extend([syn.lower() for syn in scr_synonyms[word]])

        uppercase_keywords = [k.upper() for k in keywords]
        keywords.extend(uppercase_keywords)

        return list(set(keywords))

    def _filter_products(self, products: List[Dict], keywords: List[str]) -> List[Dict]:
        filtered = []

        for product in products:
            product_name = product['product_name'].lower()

            for keyword in keywords:
                if keyword.lower() in product_name:
                    filtered.append(product)
                    break
        return filtered


