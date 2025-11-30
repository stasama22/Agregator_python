import asyncio
import random
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright


class Parser:
    def __init__(self):
        self.user_agents = [
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
        ]
    def get_rand_us(self):
        return random.choice(self.user_agents)
    async def scroll(self, page):
        height = await page.evaluate('document.body.scrollHeight')
        m_roll = 10
        scrolls = 0
        while scrolls < m_roll:
            await page.evaluate(f"window.scrollTo(0, document.body.scrollHeight);")
            await page.wait_for_timeout(500)
            scrolls += 1
            new_height = await page.evaluate(f"document.body.scrollHeight")
            if new_height == height:
                break
            height = new_height
            scrolls += 1

    async def async_parse_single(self, url):
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            us_ag = self.get_rand_us()
            context = await browser.new_context(user_agent=us_ag)
            page = await context.new_page()
            try:
                await page.goto(url, wait_until='domcontentloaded', timeout=10000)
                await page.wait_for_selector('.js-store-grid-cont', timeout=5000)
                await self.scroll(page)
                content = await page.content()
                bs = BeautifulSoup(content, 'lxml')
                products = self.extract_prod(bs)
                return products
            except Exception as e:
                print(e)
            finally:
                await browser.close()
                await context.close()
    async def multi_parse(self, urls):
        all_products = []
        for url in urls:
            m = await self.async_parse_single(url)
            all_products.extend(m)
        return all_products
    def print_all_products(self, array):
        for i in range(len(array)):
            print(array[i])
    def extract_prod(self, bs):
        products = bs.find('div', class_='js-store-grid-cont')
        product_cards = products.find_all(class_=lambda x: x and "js-product t-store__card t-store__stretch-col t-store__stretch-col_33 t-align_center t-item" in x)
        ret_products = []
        if product_cards:
            for i in product_cards:
                data = {
                    'product_name': self.get_name(i),
                    'product_price': self.get_price(i),
                    'product_url': i.get('data-product-url')
                }
                ret_products.append(data)
        return ret_products

    def get_name(self, product_card):
        product_name = product_card.find(class_='js-store-prod-name')
        return product_name.text if product_name else None

    def get_price(self, product_card):
        product_price = product_card.find(class_='js-product-price')
        return product_price.text if product_price else None