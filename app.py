from flask import Flask, render_template, request, jsonify
from wdata_base import DatabaseManager

app = Flask(__name__)
app.secret_key = 'secret-key-123'
db = DatabaseManager()

db.ensure_database_exists()


@app.route('/')
def index():
    return render_template('index.html')

@app.route('/search', methods=['GET'])
def search():
    search_query = request.args.get('q', '').strip()
    limit = int(request.args.get('limit', 50))

    try:
        products = db.search_products(search_text=search_query, limit=limit)

        for product in products:
            if 'parsed_date' in product and product['parsed_date']:
                product['parsed_date'] = product['parsed_date'].strftime('%Y-%m-%d %H:%M:%S')

        return jsonify({
            'success': True,
            'count': len(products),
            'products': products,
            'query': search_query
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500

if __name__ == '__main__':
    app.run(debug=True, port=5000)