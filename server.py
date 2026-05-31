from http.server import HTTPServer, BaseHTTPRequestHandler
import json
import os
from urllib.parse import urlparse, parse_qs
import database

class RequestHandler(BaseHTTPRequestHandler):
    def send_json(self, data, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode('utf-8'))

    def send_html(self, content, status=200):
        self.send_response(status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.end_headers()
        self.wfile.write(content.encode('utf-8'))

    def do_OPTIONS(self):
        self.send_json({})

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/' or path == '':
            with open(os.path.join(os.path.dirname(__file__), 'index.html'), 'r', encoding='utf-8') as f:
                self.send_html(f.read())
            return

        if path == '/api/motorboats':
            boats = database.get_all_motorboats()
            self.send_json({'success': True, 'data': boats})
            return

        if path == '/api/members':
            members = database.get_all_members()
            self.send_json({'success': True, 'data': members})
            return

        if path == '/api/reservations':
            reservations = database.get_all_reservations()
            self.send_json({'success': True, 'data': reservations})
            return

        if path == '/api/maintenance':
            records = database.get_all_maintenance()
            self.send_json({'success': True, 'data': records})
            return

        self.send_json({'success': False, 'error': 'Not found'}, 404)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}

        if path == '/api/motorboats':
            try:
                boat_id = database.create_motorboat(
                    data['name'], data['model'],
                    data['horsepower'], data['status']
                )
                self.send_json({'success': True, 'id': boat_id})
            except ValueError as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path == '/api/members':
            try:
                member_id = database.create_member(
                    data['nickname'], data['phone'], data['license_type']
                )
                self.send_json({'success': True, 'id': member_id})
            except ValueError as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path == '/api/reservations':
            try:
                reservation_id, error = database.create_reservation(
                    data['member_id'], data['motorboat_id'],
                    data['date'], data['start_time'],
                    data['end_time'], data['purpose']
                )
                if error:
                    self.send_json({'success': False, 'error': error})
                else:
                    self.send_json({'success': True, 'id': reservation_id})
            except ValueError as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path == '/api/maintenance':
            try:
                maintenance_id = database.create_maintenance(
                    data['motorboat_id'], data['maintenance_type'],
                    data['date'], data['cost']
                )
                self.send_json({'success': True, 'id': maintenance_id})
            except ValueError as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        self.send_json({'success': False, 'error': 'Not found'}, 404)

    def do_PUT(self):
        parsed = urlparse(self.path)
        path = parsed.path
        content_length = int(self.headers.get('Content-Length', 0))
        body = self.rfile.read(content_length).decode('utf-8')
        data = json.loads(body) if body else {}

        if path.startswith('/api/motorboats/'):
            try:
                boat_id = int(path.split('/')[-1])
                affected = database.update_motorboat(
                    boat_id, data['name'], data['model'],
                    data['horsepower'], data['status']
                )
                self.send_json({'success': affected > 0})
            except ValueError as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        if path.startswith('/api/members/'):
            try:
                member_id = int(path.split('/')[-1])
                affected = database.update_member(
                    member_id, data['nickname'], data['phone'], data['license_type']
                )
                self.send_json({'success': affected > 0})
            except ValueError as e:
                self.send_json({'success': False, 'error': str(e)})
            return

        self.send_json({'success': False, 'error': 'Not found'}, 404)

    def do_DELETE(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith('/api/motorboats/'):
            boat_id = int(path.split('/')[-1])
            affected = database.delete_motorboat(boat_id)
            self.send_json({'success': affected > 0})
            return

        if path.startswith('/api/members/'):
            member_id = int(path.split('/')[-1])
            affected = database.delete_member(member_id)
            self.send_json({'success': affected > 0})
            return

        if path.startswith('/api/reservations/'):
            reservation_id = int(path.split('/')[-1])
            affected = database.delete_reservation(reservation_id)
            self.send_json({'success': affected > 0})
            return

        if path.startswith('/api/maintenance/'):
            maintenance_id = int(path.split('/')[-1])
            affected = database.delete_maintenance(maintenance_id)
            self.send_json({'success': affected > 0})
            return

        self.send_json({'success': False, 'error': 'Not found'}, 404)

    def log_message(self, format, *args):
        pass

def run():
    database.init_db()
    server = HTTPServer(('localhost', 3748), RequestHandler)
    print('Server running at http://localhost:3748')
    server.serve_forever()

if __name__ == '__main__':
    run()
