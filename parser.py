import asyncio
import random
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from typing import List, Dict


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
        for _ in range(5):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await asyncio.sleep(0.5)

    async def parse_page(self, url: str) -> List[Dict]:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            context = await browser.new_context(user_agent=self.get_random_user_agent())
            page = await context.new_page()

            try:
                print(f"Парсим: {url}")
                await page.goto(url, wait_until='domcontentloaded', timeout=10000)

                try:
                    await page.wait_for_selector('.js-store-grid-cont', timeout=5000)
                except:
                    print("Контейнер не найден, продолжаем...")

                await self.scroll_page(page)

                content = await page.content()
                soup = BeautifulSoup(content, 'lxml')

                products = self.extract_products(soup)
                return products

            except Exception as e:
                print(f"Ошибка при парсинге: {e}")
                return []
            finally:
                await browser.close()

    def extract_products(self, soup: BeautifulSoup) -> List[Dict]:
        products = []

        container = soup.find('div', class_='js-store-grid-cont')
        if not container:
            return products

        product_cards = container.find_all(class_=lambda
            x: x and "js-product t-store__card t-store__stretch-col t-store__stretch-col_33 t-align_center t-item" in x)

        if not product_cards:
            product_cards = container.find_all('div', class_=lambda x: x and 'js-product' in x and 't-store__card' in x)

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
                    product_url = 'https://scrmerch.ru' + product_url

                products.append({
                    'product_name': name_elem.text.strip(),
                    'product_price': price_elem.text.strip(),
                    'product_url': product_url,
                    'product_img': product_img
                })

            except Exception as e:
                continue

        return products