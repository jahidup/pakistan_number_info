from flask import Flask, request, jsonify
import requests
import time
from zoneinfo import ZoneInfo  # Python 3.9+ built‑in

app = Flask(__name__)
app.config['JSONIFY_PRETTYPRINT_REGULAR'] = True  # Pretty JSON response

# ---------- Configuration ----------
API_KEY = "nonmetal786non"   # ⚠️ API key yahi se change kar lena jab zarurat ho
TIMEZONE = "Asia/Karachi"    # Pakistan timezone (UTC+5)
# ------------------------------------

# Rate limiting dictionary (in‑memory, har serverless instance ke liye alag)
rate_limit = {}

def get_client_ip():
    if request.headers.get('X-Forwarded-For'):
        return request.headers.get('X-Forwarded-For').split(',')[0]
    return request.remote_addr

def check_rate_limit(ip, limit=500, window=60):
    """Check if IP ne 1 minute mein 500 requests se zyada kar diye"""
    current_time = time.time()
    if ip in rate_limit:
        timestamps = [t for t in rate_limit[ip] if current_time - t < window]
        if len(timestamps) >= limit:
            return False
        rate_limit[ip] = timestamps
    else:
        rate_limit[ip] = []
    rate_limit[ip].append(current_time)
    return True

def get_pakistan_time():
    """Return current time in Pakistan as formatted string and epoch"""
    now = time.time()
    from datetime import datetime
    utc_dt = datetime.fromtimestamp(now, tz=ZoneInfo("UTC"))
    pkt_dt = utc_dt.astimezone(ZoneInfo(TIMEZONE))
    return pkt_dt.strftime("%Y-%m-%d %H:%M:%S %Z"), now


@app.route('/api', methods=['GET', 'POST'])
def search():
    """
    Main API endpoint:
    Usage: /api?key=nonmetal786non&number=3359736848
    Supports GET and POST (JSON body me key & number bhej sakte ho)
    """
    # ---------- Get API key and number ----------
    if request.method == 'GET':
        api_key = request.args.get('key', '').strip()
        number = request.args.get('number', '').strip()
    else:  # POST
        data = request.get_json(silent=True)
        if not data:
            return jsonify({'success': False, 'error': 'Invalid JSON body', 'developer': '@Nullprotocol_X'}), 400
        api_key = data.get('key', '').strip()
        number = data.get('number', '').strip()

    # ---------- API Key Validation ----------
    if not api_key or api_key != API_KEY:
        return jsonify({
            'success': False,
            'error': 'Invalid or missing API key. Use ?key=your_key',
            'developer': '@Nullprotocol_X'
        }), 401

    # ---------- Number validation ----------
    if not number:
        return jsonify({
            'success': False,
            'error': 'Parameter "number" is required (10-digit mobile or 13-digit CNIC)',
            'developer': '@Nullprotocol_X'
        }), 400

    if len(number) not in [10, 13] or not number.isdigit():
        return jsonify({
            'success': False,
            'error': 'Number must be 10 digits (mobile) or 13 digits (CNIC), numeric only',
            'developer': '@Nullprotocol_X'
        }), 400

    # ---------- Rate Limiting (500 req/min per IP) ----------
    ip = get_client_ip()
    if not check_rate_limit(ip):
        return jsonify({
            'success': False,
            'error': 'Rate limit exceeded. Max 500 requests per minute per IP.',
            'developer': '@Nullprotocol_X'
        }), 429

    # ---------- Type detection (optional 'type' param check) ----------
    query_type = 'sim' if len(number) == 10 else 'cnic'
    # Agar 'type' query parameter bhi aaya hai to validate kar sakte ho (optional)
    req_type = request.args.get('type', '').strip() if request.method == 'GET' else data.get('type', '').strip() if request.method == 'POST' else ''
    if req_type and req_type.lower() != 'pak':
        return jsonify({
            'success': False,
            'error': 'Only type=Pak is supported at the moment.',
            'developer': '@Nullprotocol_X'
        }), 400

    # ---------- Prepare request to simownership.com ----------
    form_data = {
        'post_id': '413',
        'form_id': '5e17544',
        'referer_title': 'Search SIM and CNIC Details - Instant Ownership Check',
        'queried_id': '413',
        'form_fields[search]': number,
        'action': 'elementor_pro_forms_send_form',
        'referrer': 'https://simownership.com/search/'
    }

    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
        'Accept': 'application/json, text/javascript, */*; q=0.01',
        'X-Requested-With': 'XMLHttpRequest',
        'Origin': 'https://simownership.com',
        'Referer': 'https://simownership.com/search/',
        'Content-Type': 'application/x-www-form-urlencoded'
    }

    try:
        response = requests.post(
            'https://simownership.com/wp-admin/admin-ajax.php',
            headers=headers,
            data=form_data,
            timeout=30
        )

        if response.status_code == 200:
            api_data = response.json()

            if api_data.get('success') and api_data.get('data', {}).get('data', {}).get('results'):
                results = api_data['data']['data']['results']
                pkt_time, epoch = get_pakistan_time()
                return jsonify({
                    'success': True,
                    'number': number,
                    'type': query_type,
                    'results': results,
                    'count': len(results),
                    'timestamp': epoch,
                    'datetime': pkt_time,
                    'timezone': TIMEZONE,
                    'developer': '@Nullprotocol_X'
                })
            else:
                return jsonify({
                    'success': False,
                    'number': number,
                    'type': query_type,
                    'error': 'No records found',
                    'results': [],
                    'developer': '@Nullprotocol_X'
                }), 404
        else:
            return jsonify({
                'success': False,
                'error': f'Upstream service returned status {response.status_code}',
                'developer': '@Nullprotocol_X'
            }), 503

    except requests.exceptions.Timeout:
        return jsonify({
            'success': False,
            'error': 'Request timeout',
            'developer': '@Nullprotocol_X'
        }), 504
    except Exception as e:
        return jsonify({
            'success': False,
            'error': str(e),
            'developer': '@Nullprotocol_X'
        }), 500


@app.route('/api/health', methods=['GET'])
def health():
    """Health check endpoint (no API key needed)"""
    pkt_time, epoch = get_pakistan_time()
    return jsonify({
        'status': 'ok',
        'timestamp': epoch,
        'datetime': pkt_time,
        'timezone': TIMEZONE,
        'service': 'Pakistan Number Info API',
        'developer': '@Nullprotocol_X'
    })

@app.route('/api/docs', methods=['GET'])
def docs():
    """API documentation"""
    return jsonify({
        'name': 'Pakistan Number Info API v2.0',
        'developer': '@Nullprotocol_X',
        'usage': {
            'endpoint': '/api',
            'method': 'GET (recommended)',
            'params': {
                'key': 'API key (default: nonmetal786non)',
                'number': '10-digit mobile or 13-digit CNIC',
                'type': '(optional) Pak'
            },
            'example': '/api?key=nonmetal786non&number=3359736848&type=Pak'
        },
        'rate_limit': '500 requests per minute per IP',
        'other_endpoints': {
            '/api/health': 'Check API status',
            '/api/docs': 'This documentation'
        }
    })