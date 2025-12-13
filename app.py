from flask import Flask, render_template, request, jsonify
from wdata_base import DatabaseManager

app = Flask(__name__)
app.secret_key = 'secret-key-123'
db = DatabaseManager()

db.ensure_database_exists()


@app.route('/')
def index():
    return render_template('index.html')


@app.route('/stats')
def stats():
    try:
        stats_data = db.get_statistics()

        if stats_data.get('first_parsed'):
            stats_data['first_parsed'] = stats_data['first_parsed'].strftime('%Y-%m-%d %H:%M:%S')
        if stats_data.get('last_parsed'):
            stats_data['last_parsed'] = stats_data['last_parsed'].strftime('%Y-%m-%d %H:%M:%S')

        stats_data['total_products'] = stats_data.get('total_products', 0)
        stats_data['unique_days'] = stats_data.get('unique_days', 0)

        return jsonify({
            'success': True,
            'stats': stats_data
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/parse', methods=['POST'])
def parse():
    return jsonify({
        'success': False,
        'message': 'Парсинг отключен. Используйте отдельный скрипт для парсинга.'
    }), 501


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


@app.route('/clear', methods=['POST'])
def clear():
    try:
        deleted = db.delete_products(days_old=0)
        return jsonify({
            'success': True,
            'message': f'База данных очищена. Удалено {deleted} товаров'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/delete', methods=['POST'])
def delete():
    try:
        days_old = int(request.form.get('days_old', 30))
        deleted = db.delete_products(days_old=days_old)

        return jsonify({
            'success': True,
            'message': f'Удалено {deleted} товаров старше {days_old} дней'
        })
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@app.route('/api/parsing_status')
def api_parsing_status():
    return jsonify({
        'parsing_in_progress': False,
        'last_parsed_url': None
    })

@app.route('/favicon.ico')
def favicon():
    return '', 404


@app.errorhandler(404)
def not_found(e):
    return jsonify({'success': False, 'error': 'Not found'}), 404


@app.errorhandler(500)
def server_error(e):
    return jsonify({'success': False, 'error': 'Internal server error'}), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)